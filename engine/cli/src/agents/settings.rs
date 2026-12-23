//! Adds itl's hook to the settings of Claude Code and takes it out again. The file is the user's: every
//! value that is not ours is copied as it stands and in its place, and the file changes in one step.
use crate::Result;
use itl_local::fresh;
use serde::{de::{MapAccess, Visitor}, Deserialize, Deserializer};
use serde_json::{json, value::RawValue, Value};
use std::{env, fs::{self, File}, io::{ErrorKind, Read, Write}, os::unix::fs::{MetadataExt, OpenOptionsExt}, path::{Path, PathBuf}};

/// The fields of a JSON object in their order, each value as the text it has in the file.
struct Fields<'a>(Vec<(String, &'a RawValue)>);

impl<'de: 'a, 'a> Deserialize<'de> for Fields<'a> {
    fn deserialize<D: Deserializer<'de>>(d: D) -> std::result::Result<Self, D::Error> {
        struct Object;
        impl<'de> Visitor<'de> for Object {
            type Value = Fields<'de>;
            fn expecting(&self, f: &mut std::fmt::Formatter) -> std::fmt::Result { f.write_str("an object") }
            fn visit_map<A: MapAccess<'de>>(self, mut map: A) -> std::result::Result<Fields<'de>, A::Error> {
                let mut fields = Vec::new();
                while let Some(field) = map.next_entry()? { fields.push(field); }
                Ok(Fields(fields))
            }
        }
        d.deserialize_map(Object)
    }
}

fn fields(json: &str) -> Result<Vec<(String, String)>> {
    let Fields(fields) = serde_json::from_str(json)?;
    let fields: Vec<_> = fields.into_iter().map(|(name, value)| (name, value.get().to_owned())).collect();
    // Which of two equal names counts is up to each reader.
    if (1..fields.len()).any(|i| fields[..i].iter().any(|(name, _)| *name == fields[i].0)) {
        return Err("a name appears twice".into());
    }
    Ok(fields)
}

fn items(json: &str) -> Result<Vec<String>> {
    Ok(serde_json::from_str::<Vec<&RawValue>>(json)?.into_iter().map(|item| item.get().to_owned()).collect())
}

/// Values that take a line each, between a pair of brackets at this depth.
fn block(brackets: [char; 2], lines: &[String], depth: usize) -> String {
    let [open, close] = brackets;
    if lines.is_empty() { return format!("{open}{close}"); }
    let (outer, inner) = ("  ".repeat(depth), "  ".repeat(depth + 1));
    format!("{open}\n{inner}{}\n{outer}{close}", lines.join(&format!(",\n{inner}")))
}

fn object(fields: &[(String, String)], depth: usize) -> String {
    let lines: Vec<_> = fields.iter().map(|(name, value)| format!("{}: {value}", json!(name))).collect();
    block(['{', '}'], &lines, depth)
}

const ENDING: &str = " hook claude 2>/dev/null || :";

/// The line that Claude Code runs for each hook. An itl that is missing, broken or too old to know `hook`
/// must not stop the agent. Claude Code reads exit status 2 as a refusal, and itl says that to any
/// command it does not know. So the line hides every message and always succeeds.
pub fn line(program: &Path) -> Result<String> {
    let path = program.to_str().filter(|path| !path.contains(char::is_control)).ok_or("the path to itl is not plain text")?;
    let plain = path.bytes().all(|b| b.is_ascii_alphanumeric() || b"/._-+".contains(&b));
    let path = if plain { path.to_owned() } else { format!("'{}'", path.replace('\'', "'\\''")) };
    Ok(path + ENDING)
}

/// The program that one of our lines calls. None for any other line.
fn program(line: &str) -> Option<PathBuf> {
    let path = line.strip_suffix(ENDING)?;
    let path = match path.strip_prefix('\'') {
        Some(quoted) => quoted.strip_suffix('\'')?.replace("'\\''", "'"),
        None => path.to_owned(),
    };
    // The user's own line can end with the same words. Ours is a path and nothing else before them.
    let path = PathBuf::from(path);
    (path.is_absolute() && path.file_name().is_some_and(|name| name == "itl")
        && self::line(&path).ok().as_deref() == Some(line)).then_some(path)
}

fn ours(hook: &str) -> Option<String> {
    let hook: Value = serde_json::from_str(hook).ok()?;
    hook["command"].as_str().filter(|line| program(line).is_some()).map(str::to_owned)
}

/// Every line of ours, with the hook it is for.
fn present(text: &str) -> Result<Vec<(String, String)>> {
    let mut lines = Vec::new();
    for (_, hooks) in fields(text)?.iter().filter(|(name, _)| name == "hooks") {
        for (event, groups) in fields(hooks)? {
            for group in items(&groups)? {
                for (_, hooks) in fields(&group)?.iter().filter(|(name, _)| name == "hooks") {
                    lines.extend(items(hooks)?.iter().filter_map(|hook| ours(hook)).map(|line| (event.clone(), line)));
                }
            }
        }
    }
    Ok(lines)
}

/// The settings with exactly one line of ours for each of these events, behind the user's own hooks.
/// Without a line, take ours out.
fn edit(text: &str, events: &[&str], line: Option<&str>) -> Result<String> {
    let mut lines = present(text)?;
    lines.sort();
    let mut wanted: Vec<_> = line.iter().flat_map(|line| events.iter().map(|event| (event.to_string(), line.to_string()))).collect();
    wanted.sort();
    if lines == wanted { return Ok(text.to_owned()); }

    let mut top = fields(text)?;
    if !top.iter().any(|(name, _)| name == "hooks") { top.push(("hooks".into(), "{}".into())); }
    let hooks = &mut top.iter_mut().find(|(name, _)| name == "hooks").expect("just added").1;
    let mut kept = Vec::new();
    for (event, mut groups) in fields(hooks)? {
        if lines.iter().any(|(name, _)| *name == event) {
            let mut others = Vec::new();
            for group in items(&groups)? {
                let mut parts = fields(&group)?;
                let Some((_, list)) = parts.iter_mut().find(|(name, _)| name == "hooks") else { others.push(group); continue };
                let all = items(list)?;
                let theirs: Vec<_> = all.iter().filter(|hook| ours(hook).is_none()).cloned().collect();
                if theirs.len() == all.len() { others.push(group); continue; }
                if theirs.is_empty() { continue; }
                *list = block(['[', ']'], &theirs, 4);
                others.push(object(&parts, 3));
            }
            if others.is_empty() { continue; }
            groups = block(['[', ']'], &others, 2);
        }
        kept.push((event, groups));
    }
    if let Some(line) = line {
        let hook = object(&[("type".into(), json!("command").to_string()), ("command".into(), json!(line).to_string()),
                            ("timeout".into(), "5".into())], 5);
        let group = object(&[("hooks".into(), block(['[', ']'], &[hook], 4))], 3);
        for event in events {
            match kept.iter_mut().find(|(name, _)| name == event) {
                Some((_, groups)) => *groups = block(['[', ']'], &[items(groups)?, vec![group.clone()]].concat(), 2),
                None => kept.push((event.to_string(), block(['[', ']'], &[group.clone()], 2))),
            }
        }
    }
    *hooks = object(&kept, 1);
    if kept.is_empty() { top.retain(|(name, _)| name != "hooks"); }
    Ok(object(&top, 0) + &text[text.trim_end().len()..])
}

pub struct Settings(PathBuf);

pub enum Registration {
    Disabled,
    Missing,
    Installed(PathBuf),
}

impl Settings {
    /// The user's own settings file, which applies in every project.
    pub fn user() -> Result<Self> {
        let set = |name| env::var_os(name).filter(|value| !value.is_empty()).map(PathBuf::from);
        let dir = set("CLAUDE_CONFIG_DIR").or_else(|| Some(set("HOME")?.join(".claude"))).ok_or("no home folder")?;
        Ok(Self(dir.join("settings.json")))
    }

    pub fn path(&self) -> &Path { &self.0 }

    fn read(&self) -> Result<Option<String>> {
        let failed = |e: std::io::Error| format!("cannot read {} ({e})", self.0.display());
        let mut file = match File::options().read(true).custom_flags(libc::O_NONBLOCK).open(&self.0) {
            Ok(file) => file,
            Err(e) if e.kind() == ErrorKind::NotFound && !self.0.is_symlink() => return Ok(None),
            Err(e) => return Err(failed(e).into()),
        };
        let meta = file.metadata().map_err(failed)?;
        if !meta.is_file() || meta.nlink() != 1 {
            return Err(format!("{} must be a regular file without other hard links, because itl replaces it", self.0.display()).into());
        }
        let mut text = String::new();
        file.read_to_string(&mut text).map_err(failed)?;
        Ok(Some(text))
    }

    /// Inspect only the user's file. Other settings may override it for a particular client.
    pub fn registration(&self, events: &[&str]) -> Result<Registration> {
        let text = self.read()?.unwrap_or("{}".into());
        let top = fields(&text).map_err(|e| self.unclear(&*e))?;
        if top.iter().any(|(name, value)| name == "disableAllHooks" && value == "true") {
            return Ok(Registration::Disabled);
        }
        let lines = present(&text).map_err(|e| self.unclear(&*e))?;
        let Some((_, command)) = lines.first() else { return Ok(Registration::Missing) };
        let complete = events.iter().all(|event| lines.iter().any(|(name, line)| name == event && line == command));
        Ok(program(command).filter(|_| complete).map_or(Registration::Missing, Registration::Installed))
    }

    fn unclear(&self, why: &dyn std::error::Error) -> String {
        format!("{} is not the JSON that itl expects ({why}), so nothing was changed", self.0.display())
    }

    /// Returns whether the file had to change.
    pub fn change(&self, events: &[&str], line: Option<&str>) -> Result<bool> {
        let old = self.read()?;
        let text = old.as_deref().unwrap_or("{}\n");
        let new = edit(text, events, line).map_err(|e| self.unclear(&*e))?;
        if new == text { return Ok(false); }
        // Behind a link there is often a folder with the user's own settings. Change the file there.
        let file = self.0.canonicalize().unwrap_or_else(|_| self.0.clone());
        let failed = |e: std::io::Error| format!("cannot change {} ({e})", self.0.display());
        let dir = file.parent().ok_or("no folder for the settings")?;
        fs::create_dir_all(dir).map_err(failed)?;
        let temp = dir.join(format!(".settings-{}", fresh()?));
        let write = || -> std::io::Result<()> {
            let mut copy = File::options().write(true).create_new(true).mode(0o600).open(&temp)?;
            copy.write_all(new.as_bytes())?;
            if old.is_some() { copy.set_permissions(file.metadata()?.permissions())?; }
            copy.sync_all()
        };
        let result = write().map_err(failed).and_then(|()| {
            if self.read().ok() != Some(old) {
                return Err(format!("{} changed at the same moment. Run this again", self.0.display()));
            }
            fs::rename(&temp, &file).map_err(failed)
        });
        if result.is_err() { let _ = fs::remove_file(&temp); }
        result?;
        Ok(true)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const EVENTS: [&str; 2] = ["Stop", "PreToolUse"];

    /// Settings as people have them: their own order, numbers, escapes and hooks.
    const THEIRS: &str = r#"{
  "zebra": 1.50,
  "permissions": {
    "deny": ["Read(~/.ssh/*)"]
  },
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Bash",
        "hooks": [
          {
            "type": "command",
            "command": "check \u0022$X\u0022"
          }
        ]
      }
    ],
    "Notification": [ {"hooks": []} ]
  },
  "model": "opus"
}
"#;

    #[test]
    fn a_hook_joins_the_users_own_settings_and_leaves_them_as_they_were() {
        let line = line(Path::new("/home/sam/.cargo/bin/itl")).unwrap();
        let added = edit(THEIRS, &EVENTS, Some(&line)).unwrap();
        for part in ["\"zebra\": 1.50", "check \\u0022$X\\u0022", "\"Notification\": [ {\"hooks\": []} ]"] {
            assert!(added.contains(part), "{added}");
        }
        // Theirs come first, so an approval that counts positions still fits them.
        let groups = serde_json::from_str::<Value>(&added).unwrap()["hooks"]["PreToolUse"].clone();
        assert_eq!((&groups[0]["matcher"], &groups[1]["hooks"][0]["command"]), (&json!("Bash"), &json!(line)));
        assert_eq!(edit(&added, &EVENTS, Some(&line)).unwrap(), added);
        assert_eq!(edit(&added, &EVENTS, None).unwrap(), THEIRS);

        // After a move the old line goes. A hook the user put beside ours stays.
        let moved = super::line(Path::new("/opt/it's here/itl")).unwrap();
        assert_eq!(program(&moved).unwrap(), Path::new("/opt/it's here/itl"));
        for prefix in ["env CUSTOM=yes ", "/usr/bin/env ", "echo ok && "] {
            let wrapper = format!("{prefix}{line}");
            assert!(program(&wrapper).is_none());
            let own = json!({"hooks":{"Stop":[{"hooks":[{"type":"command","command":wrapper}]}]}});
            let both = edit(&own.to_string(), &EVENTS, Some(&line)).unwrap();
            let left = edit(&both, &EVENTS, None).unwrap();
            assert_eq!(serde_json::from_str::<Value>(&left).unwrap(), own);
        }
        assert_eq!(edit(&added, &EVENTS, Some(&moved)).unwrap(), edit(THEIRS, &EVENTS, Some(&moved)).unwrap());
        let shared = json!({"hooks": {"Stop": [{"hooks": [{"command": line}, {"command": "say done"}]}]}}).to_string();
        let left: Value = serde_json::from_str(&edit(&shared, &EVENTS, None).unwrap()).unwrap();
        assert_eq!(left, json!({"hooks": {"Stop": [{"hooks": [{"command": "say done"}]}]}}));

        assert_eq!(edit(&edit("{}\n", &EVENTS, Some(&line)).unwrap(), &EVENTS, None).unwrap(), "{}\n");
        for broken in ["", "[]", "{\"hooks\": []}", "{\"hooks\": {}, \"hooks\": {}}", "{\"hooks\": {\"Stop\": 1}}", "// mine\n{}"] {
            assert!(edit(broken, &EVENTS, Some(&line)).is_err(), "{broken}");
        }
    }
}
