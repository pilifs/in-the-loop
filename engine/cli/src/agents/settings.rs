//! Adds itl's hook to the settings of a client and takes it out again. The file is the user's: every
//! value that is not ours is copied as it stands and in its place, and the file changes in one step.
use crate::{events::hooks::Client, Result};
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

const ENDING: &str = " 2>/dev/null || :";

/// The line that the client runs for each hook. An itl that is missing, broken or too old to know `hook`
/// must not stop the agent. Claude Code and Codex read exit status 2 as a refusal, and itl says that to
/// any command it does not know. So the line hides every message and always succeeds.
pub fn line(client: &Client, program: &Path) -> Result<String> {
    let path = program.to_str().filter(|path| !path.contains(char::is_control)).ok_or("the path to itl is not plain text")?;
    let plain = path.bytes().all(|b| b.is_ascii_alphanumeric() || b"/._-+".contains(&b));
    let path = if plain { path.to_owned() } else { format!("'{}'", path.replace('\'', "'\\''")) };
    Ok(format!("{path} hook {}{ENDING}", client.name))
}

/// The program that one of our lines calls. None for any other line.
fn program(client: &Client, line: &str) -> Option<PathBuf> {
    let path = line.strip_suffix(ENDING)?.strip_suffix(client.name)?.strip_suffix(" hook ")?;
    let path = match path.strip_prefix('\'') {
        Some(quoted) => quoted.strip_suffix('\'')?.replace("'\\''", "'"),
        None => path.to_owned(),
    };
    // The user's own line can end with the same words. Ours is a path and nothing else before them.
    let path = PathBuf::from(path);
    (path.is_absolute() && path.file_name().is_some_and(|name| name == "itl")
        && self::line(client, &path).ok().as_deref() == Some(line)).then_some(path)
}

fn ours(client: &Client, hook: &str) -> Option<String> {
    let hook: Value = serde_json::from_str(hook).ok()?;
    hook["command"].as_str().filter(|line| program(client, line).is_some()).map(str::to_owned)
}

/// The field of the file with our hooks. agy has named groups of them, and one of these is ours.
fn section(client: &Client) -> &'static str { if client.name == "agy" { "itl" } else { "hooks" } }

/// agy's user can switch a group off and leave it in the file.
fn off(client: &Client, field: &str, value: &str) -> bool { client.name == "agy" && field == "enabled" && value == "false" }

/// Every line of ours, with the hook it is for.
fn present(client: &Client, text: &str) -> Result<Vec<(String, String)>> {
    let mut lines = Vec::new();
    for (_, hooks) in fields(text)?.iter().filter(|(name, _)| name == section(client)) {
        for (event, groups) in fields(hooks)? {
            if client.name == "agy" && event == "enabled" { continue; }
            for group in items(&groups)? {
                lines.extend(ours(client, &group).map(|line| (event.clone(), line)));
                for (_, hooks) in fields(&group)?.iter().filter(|(name, _)| name == "hooks") {
                    lines.extend(items(hooks)?.iter().filter_map(|hook| ours(client, hook)).map(|line| (event.clone(), line)));
                }
            }
        }
    }
    Ok(lines)
}

/// Our entry for one event, in the client's format.
fn entry(client: &Client, event: &str, line: &str) -> String {
    let agy = client.name == "agy";
    // Codex allows these two no more than three seconds and warns if they ask for more.
    let seconds = if client.name == "codex" && matches!(event, "SessionEnd" | "Interrupt") { "3" } else { "5" };
    let hook = |depth| object(&[("type".into(), json!("command").to_string()), ("command".into(), json!(line).to_string()),
                                ("timeout".into(), seconds.into())], depth);
    if agy && !event.ends_with("ToolUse") { return hook(3); }
    let mut group = vec![("hooks".to_owned(), block(['[', ']'], &[hook(5)], 4))];
    if agy { group.insert(0, ("matcher".into(), json!("").to_string())); }
    object(&group, 3)
}

/// The settings with exactly one line of ours for each hook, behind the user's own. Without a line, take
/// ours out.
fn edit(client: &Client, text: &str, line: Option<&str>) -> Result<String> {
    let mut lines = present(client, text)?;
    lines.sort();
    let mut wanted: Vec<_> = line.iter().flat_map(|line| client.hooks.iter().map(|(event, _)| (event.to_string(), line.to_string()))).collect();
    wanted.sort();

    let mut top = fields(text)?;
    if !top.iter().any(|(name, _)| name == section(client)) { top.push((section(client).into(), "{}".into())); }
    let hooks = &mut top.iter_mut().find(|(name, _)| name == section(client)).expect("just added").1;
    let mut section_fields = fields(hooks)?;
    let before = section_fields.len();
    if line.is_some() { section_fields.retain(|(field, value)| !off(client, field, value)); }
    let enabling = section_fields.len() != before;
    if lines == wanted && !enabling { return Ok(text.to_owned()); }
    let mut kept = Vec::new();
    for (event, mut groups) in section_fields {
        if lines.iter().any(|(name, _)| *name == event) {
            let mut others = Vec::new();
            for group in items(&groups)? {
                if ours(client, &group).is_some() { continue; }
                let mut parts = fields(&group)?;
                let Some((_, list)) = parts.iter_mut().find(|(name, _)| name == "hooks") else { others.push(group); continue };
                let all = items(list)?;
                let theirs: Vec<_> = all.iter().filter(|hook| ours(client, hook).is_none()).cloned().collect();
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
    // Re-enabling a shared agy group would also turn on the user's own commands.
    if enabling && kept.iter().any(|(_, entries)| items(entries).is_ok_and(|items| !items.is_empty())) {
        return Err("the disabled itl group contains other commands".into());
    }
    if let Some(line) = line {
        for (event, _) in client.hooks {
            let group = entry(client, event, line);
            match kept.iter_mut().find(|(name, _)| name == event) {
                Some((_, groups)) => *groups = block(['[', ']'], &[items(groups)?, vec![group]].concat(), 2),
                None => kept.push((event.to_string(), block(['[', ']'], &[group], 2))),
            }
        }
    }
    *hooks = object(&kept, 1);
    if kept.iter().all(|(field, value)| off(client, field, value)) { top.retain(|(name, _)| name != section(client)); }
    Ok(object(&top, 0) + &text[text.trim_end().len()..])
}

/// A file can be missing, or there and still empty.
fn text(file: &Option<String>) -> &str { file.as_deref().filter(|text| !text.trim().is_empty()).unwrap_or("{}\n") }

/// A file with the user's own hooks for one client, which apply in every project.
pub struct Settings { client: &'static Client, path: PathBuf }

impl Settings {
    pub fn of(client: &'static Client) -> Result<Self> {
        let set = |name| env::var_os(name).filter(|value| !value.is_empty()).map(PathBuf::from);
        let home = |folder: &str| Some(set("HOME")?.join(folder));
        let path = match client.name {
            "claude" => set("CLAUDE_CONFIG_DIR").or_else(|| home(".claude")).map(|dir| dir.join("settings.json")),
            "codex" => set("CODEX_HOME").or_else(|| home(".codex")).map(|dir| dir.join("hooks.json")),
            _ => home(".gemini/config/hooks.json"),
        };
        Ok(Self { client, path: path.ok_or("no home folder")? })
    }

    pub fn path(&self) -> &Path { &self.path }

    fn read(&self) -> Result<Option<String>> {
        let failed = |e: std::io::Error| format!("cannot read {} ({e})", self.path.display());
        let mut file = match File::options().read(true).custom_flags(libc::O_NONBLOCK).open(&self.path) {
            Ok(file) => file,
            Err(e) if e.kind() == ErrorKind::NotFound && !self.path.is_symlink() => return Ok(None),
            Err(e) => return Err(failed(e).into()),
        };
        let meta = file.metadata().map_err(failed)?;
        if !meta.is_file() || meta.nlink() != 1 {
            return Err(format!("{} must be a regular file without other hard links, because itl replaces it", self.path.display()).into());
        }
        let mut text = String::new();
        file.read_to_string(&mut text).map_err(failed)?;
        Ok(Some(text))
    }

    /// The program that the hooks call, if each of them is there and on.
    pub fn program(&self) -> Result<Option<PathBuf>> {
        let old = self.read()?;
        let text = text(&old);
        let top = fields(text).map_err(|e| self.unclear(&*e))?;
        if self.client.name == "claude" && top.iter().any(|(name, value)| name == "disableAllHooks" && value == "true") {
            return Err(format!("{} switches all hooks off (disableAllHooks), so nothing is recorded", self.path.display()).into());
        }
        let lines = present(self.client, text).map_err(|e| self.unclear(&*e))?;
        let Some((_, line)) = lines.first() else { return Ok(None) };
        let complete = edit(self.client, text, Some(line)).map_err(|e| self.unclear(&*e))? == text;
        Ok(program(self.client, line).filter(|_| complete))
    }

    fn unclear(&self, why: &dyn std::error::Error) -> String {
        format!("cannot use {} ({why}). The file is unchanged", self.path.display())
    }

    /// Returns whether the file had to change.
    pub fn change(&self, line: Option<&str>) -> Result<bool> {
        let old = self.read()?;
        let text = text(&old);
        let new = edit(self.client, text, line).map_err(|e| self.unclear(&*e))?;
        if new == text { return Ok(false); }
        // Behind a link there is often a folder with the user's own settings. Change the file there.
        let file = self.path.canonicalize().unwrap_or_else(|_| self.path.clone());
        let failed = |e: std::io::Error| format!("cannot change {} ({e})", self.path.display());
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
                return Err(format!("{} changed at the same moment. Run this again", self.path.display()));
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
    use crate::events::hooks::CLIENTS;

    const CLAUDE: &Client = &CLIENTS[0];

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
        let line = line(CLAUDE, Path::new("/home/sam/.cargo/bin/itl")).unwrap();
        let added = edit(CLAUDE, THEIRS, Some(&line)).unwrap();
        for part in ["\"zebra\": 1.50", "check \\u0022$X\\u0022", "\"Notification\": [ {\"hooks\": []} ]"] {
            assert!(added.contains(part), "{added}");
        }
        // Theirs come first, so an approval that counts positions still fits them.
        let groups = serde_json::from_str::<Value>(&added).unwrap()["hooks"]["PreToolUse"].clone();
        assert_eq!((&groups[0]["matcher"], &groups[1]["hooks"][0]["command"]), (&json!("Bash"), &json!(line)));
        assert_eq!(edit(CLAUDE, &added, Some(&line)).unwrap(), added);
        assert_eq!(edit(CLAUDE, &added, None).unwrap(), THEIRS);

        // After a move the old line goes. A hook the user put beside ours stays.
        let moved = super::line(CLAUDE, Path::new("/opt/it's here/itl")).unwrap();
        assert_eq!(program(CLAUDE, &moved).unwrap(), Path::new("/opt/it's here/itl"));
        for prefix in ["env CUSTOM=yes ", "/usr/bin/env ", "echo ok && "] {
            let wrapper = format!("{prefix}{line}");
            assert!(program(CLAUDE, &wrapper).is_none());
            let own = json!({"hooks":{"Stop":[{"hooks":[{"type":"command","command":wrapper}]}]}});
            let both = edit(CLAUDE, &own.to_string(), Some(&line)).unwrap();
            let left = edit(CLAUDE, &both, None).unwrap();
            assert_eq!(serde_json::from_str::<Value>(&left).unwrap(), own);
        }
        assert_eq!(edit(CLAUDE, &added, Some(&moved)).unwrap(), edit(CLAUDE, THEIRS, Some(&moved)).unwrap());
        let shared = json!({"hooks": {"Stop": [{"hooks": [{"command": line}, {"command": "say done"}]}]}}).to_string();
        let left: Value = serde_json::from_str(&edit(CLAUDE, &shared, None).unwrap()).unwrap();
        assert_eq!(left, json!({"hooks": {"Stop": [{"hooks": [{"command": "say done"}]}]}}));

        assert_eq!(edit(CLAUDE, &edit(CLAUDE, "{}\n", Some(&line)).unwrap(), None).unwrap(), "{}\n");
        for broken in ["", "[]", "{\"hooks\": []}", "{\"hooks\": {}, \"hooks\": {}}", "{\"hooks\": {\"Stop\": 1}}", "// mine\n{}"] {
            assert!(edit(CLAUDE, broken, Some(&line)).is_err(), "{broken}");
        }
    }

    #[test]
    fn codex_and_agy_get_the_hook_in_the_form_they_expect() {
        let [_, codex, agy] = &CLIENTS;
        let program = Path::new("/opt/itl");
        let line = line(codex, program).unwrap();
        assert!(line.contains(" hook codex ") && super::program(agy, &line).is_none());
        let added = edit(codex, "{}", Some(&line)).unwrap();
        let hooks = serde_json::from_str::<Value>(&added).unwrap()["hooks"].clone();
        assert_eq!((&hooks["Interrupt"][0]["hooks"][0]["timeout"], &hooks["Stop"][0]["hooks"][0]["timeout"]), (&json!(3), &json!(5)));

        // agy has named groups. The user's own stay, also one of the same name.
        let own = r#"{"lint": {"Stop": [{"command": "lint"}]}, "itl": {"Stop": [{"command": "mine"}]}}"#;
        let line = super::line(agy, program).unwrap();
        let added = edit(agy, own, Some(&line)).unwrap();
        let groups: Value = serde_json::from_str(&added).unwrap();
        assert_eq!((&groups["itl"]["Stop"][1]["command"], &groups["itl"]["PreToolUse"][0]["hooks"][0]["command"]), (&json!(line), &json!(line)));
        assert_eq!(edit(agy, &added, Some(&line)).unwrap(), added);
        let same = |text: &str, other: &str| assert_eq!(serde_json::from_str::<Value>(text).unwrap(), serde_json::from_str::<Value>(other).unwrap());
        same(&edit(agy, &added, None).unwrap(), own);
        // The user can switch the group off in agy. Turning recording on switches it on again.
        let alone = edit(agy, "{}", Some(&line)).unwrap();
        let off = alone.replacen("\"itl\": {", "\"itl\": {\"enabled\": false,", 1);
        same(&edit(agy, &off, Some(&line)).unwrap(), &alone);
        same(&edit(agy, &off, None).unwrap(), "{}");
        // Re-enabling itl alone must never activate a different command.
        let mixed = added.replacen("\"itl\": {", "\"itl\": {\"enabled\": false,", 1);
        assert!(edit(agy, &mixed, Some(&line)).is_err());
        let disabled = own.replacen("\"itl\": {", "\"itl\": {\"enabled\": false,", 1);
        assert!(edit(agy, &disabled, Some(&line)).is_err());
        same(&edit(agy, &mixed, None).unwrap(), &disabled);
    }
}
