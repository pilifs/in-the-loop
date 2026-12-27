//! A stream builder can construct a default encoder and replace it before
//! use. Preserve the startup choice through the getter without identifying
//! either object with any concrete JVM reference.
//!
//! The pinned Charset.defaultCharset uses the java.base standard provider
//! (60 charsets) with a UTF-8 fallback. Each factory produces a new encoder.
//! The two final setters store the non-null action and call empty hooks on
//! these encoders. No encoding, identity, replacement bytes or type facts
//! are inferred. Other images and other operations use the usual refusal.
use super::*;

const ENCODER: &str = "java/nio/charset/CharsetEncoder";
const ACTION: &str = "java/nio/charset/CodingErrorAction";
const CONFIGURE: &str = "(Ljava/nio/charset/CodingErrorAction;)Ljava/nio/charset/CharsetEncoder;";
const OPAQUE: &str = "the encoder of the JVM's default charset depends on the startup choice";

pub(super) enum Action {
    Carry,
    Execute(Step),
}

// Match the entire straight-line expression. Neither a variable action nor
// a setter on a previously allocated encoder can enter this rule.
fn fresh_encoder(cf: &ClassFile, ops: &[Insn]) -> bool {
    use Insn::*;
    let [InvokeVirtual(new), GetStatic(first), InvokeVirtual(malformed),
         GetStatic(second), InvokeVirtual(unmappable), ..] = ops else { return false };
    let member = |i, owner, name, desc| cf.pool.member(i).is_ok_and(|m|
        (m.owner.as_str(), m.name.as_str(), m.descriptor.as_str()) == (owner, name, desc));
    member(*new, bytes::CHARSET, "newEncoder", "()Ljava/nio/charset/CharsetEncoder;")
        && [first, second].iter().all(|&&i| member(i, ACTION, "REPLACE", "Ljava/nio/charset/CodingErrorAction;"))
        && member(*malformed, ENCODER, "onMalformedInput", CONFIGURE)
        && member(*unmappable, ENCODER, "onUnmappableCharacter", CONFIGURE)
}

impl Engine<'_> {
    pub(super) fn startup_charset_step(&mut self, path: &mut Path, insn: &Insn) -> Option<Action> {
        if !matches!(insn, Insn::Return(Some(Kind::Ref)) | Insn::Goto(_) |
            Insn::IfNonNull(_) | Insn::IfNull(_) | Insn::InvokeVirtual(_)) { return None; }
        let frame = path.frames.last()?;
        let Val::Unobserved(tag) = frame.stack.last()? else { return None };
        // The message is diagnostic only. In particular, another unavailable
        // reference (e.g. an unobserved static field) might even be null.
        let charset = self.default_charset.as_ref().is_some_and(|v| Rc::ptr_eq(v, tag));
        let encoder = self.default_encoder.as_ref().is_some_and(|v| Rc::ptr_eq(v, tag));
        if !(charset || encoder) || !self.cp.is_application(&frame.class.name)
            || self.gap_mode != GapMode::Strict || self.previous.is_some() || !self.observed.is_empty()
            || !self.contracts.is_empty() || !self.summaries.is_empty() || !self.effects.is_empty()
            || !self.stand_ins.is_empty() || self.in_frame(path) || self.pure.is_some()
            || frame.lambda_return != LambdaReturn::Pass || frame.thread_local_key.is_some()
            || frame.initializes.is_some() || !self.cp.jdk()?.default_encoder_image() { return None; }

        let action = match insn {
            Insn::Return(Some(Kind::Ref)) if frame.stack.len() == 1 => {
                let caller = path.frames.iter().rev().nth(1)?;
                let result = if charset { ")Ljava/nio/charset/Charset;" } else { ")Ljava/nio/charset/CharsetEncoder;" };
                if !frame.code.descriptor.ends_with(result) || caller.lambda_return != LambdaReturn::Pass
                    || !self.cp.is_application(&caller.class.name) { return None; }
                Action::Carry
            }
            Insn::Goto(_) => Action::Carry,
            // The standard provider returns a charset or the JVM falls back to UTF-8.
            Insn::IfNonNull(target) | Insn::IfNull(target) if charset => {
                self.pop(path).ok()?;
                Action::Execute(self.conditional(path, if matches!(insn, Insn::IfNonNull(_)) { TRUE } else { FALSE }, *target))
            }
            Insn::InvokeVirtual(_) if charset && fresh_encoder(&frame.class, &frame.code.insns[frame.at..]) => {
                // On this image every standard-provider charset constructs a
                // fresh encoder. Both REPLACE actions affect only that encoder.
                // Initialize the action class normally and require its singleton.
                if let Some(step) = self.initialise(path, ACTION) { return Some(Action::Execute(step)); }
                let Some(Val::R(Some(a))) = path.statics.get(&(ACTION.into(), "REPLACE".into())) else { return None };
                if path.objects[*a].class != ACTION { return None; }
                let token = self.default_encoder.get_or_insert_with(|| OPAQUE.into()).clone();
                let frame = path.frames.last_mut()?;
                *frame.stack.last_mut()? = Val::Unobserved(token);
                frame.at += 5;
                Action::Execute(Ok(None))
            }
            _ => return None,
        };
        self.assumed.insert("Temurin 21.0.13+9 selects its default charset without an exception or application callback (all startup charset choices)".into());
        Some(action)
    }
}
