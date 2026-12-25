//! Numeric metadata for one imported prompt. Missing counts stay missing.
//! Only the final observation of each model step reaches this accumulator.
use serde::{Deserialize, Serialize};
use serde_json::Value;

#[derive(Default, Clone, Copy, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Counts {
    pub input_tokens: Option<u64>,
    pub output_tokens: Option<u64>,
    pub cache_read_input_tokens: Option<u64>,
    pub cache_creation_input_tokens: Option<u64>,
    pub reasoning_output_tokens: Option<u64>,
}

#[derive(Default, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Usage {
    pub steps: usize,
    pub incomplete_steps: usize,
    pub steps_without_usage: usize,
    #[serde(flatten)]
    pub counts: Counts,
    pub known_usage: Counts,
    // The client may report a catalog estimate or a placeholder zero.
    // Neither establishes what a provider actually billed.
    pub reported_cost_usd: Option<f64>,
    pub provider_cost_usd: Option<f64>,
}

impl Usage {
    pub fn opencode(&mut self, part: &Value) -> Option<()> {
        let u = &part["tokens"];
        let reasoning = u["reasoning"].as_u64();
        let output = match (u["output"].as_u64(), reasoning) {
            (Some(out), Some(n)) => Some(out.checked_add(n)?),
            _ => None,
        };
        self.add(Counts {
            input_tokens: u["input"].as_u64(), output_tokens: output,
            cache_read_input_tokens: u["cache"]["read"].as_u64(),
            cache_creation_input_tokens: u["cache"]["write"].as_u64(),
            reasoning_output_tokens: reasoning,
        }, &part["cost"], false)
    }

    pub fn pi(&mut self, u: &Value) -> Option<()> {
        self.add(Counts {
            input_tokens: u["input"].as_u64(), output_tokens: u["output"].as_u64(),
            cache_read_input_tokens: u["cacheRead"].as_u64(),
            cache_creation_input_tokens: u["cacheWrite"].as_u64(),
            reasoning_output_tokens: u["reasoning"].as_u64(),
        }, &u["cost"]["total"], u["cost"]["totalFromProvider"] == true)
    }

    fn add(&mut self, mut c: Counts, cost: &Value, billed: bool) -> Option<()> {
        // An interrupted provider request can leave all counters initialized to zero.
        if ![c.input_tokens, c.output_tokens, c.cache_read_input_tokens, c.cache_creation_input_tokens,
             c.reasoning_output_tokens].into_iter().flatten().any(|n| n != 0) {
            c = Counts::default();
            self.steps_without_usage += 1;
        }
        if [c.input_tokens, c.output_tokens, c.cache_read_input_tokens, c.cache_creation_input_tokens].contains(&None) {
            self.incomplete_steps += 1;
        }
        let first = self.steps == 0;
        let sum = |all: &mut Option<u64>, known: &mut Option<u64>, next: Option<u64>| {
            if let Some(n) = next { *known = Some(known.unwrap_or(0).checked_add(n)?); }
            *all = if (first || all.is_some()) && next.is_some() { *known } else { None };
            Some(())
        };
        let (a, k) = (&mut self.counts, &mut self.known_usage);
        sum(&mut a.input_tokens, &mut k.input_tokens, c.input_tokens)?;
        sum(&mut a.output_tokens, &mut k.output_tokens, c.output_tokens)?;
        sum(&mut a.cache_read_input_tokens, &mut k.cache_read_input_tokens, c.cache_read_input_tokens)?;
        sum(&mut a.cache_creation_input_tokens, &mut k.cache_creation_input_tokens, c.cache_creation_input_tokens)?;
        sum(&mut a.reasoning_output_tokens, &mut k.reasoning_output_tokens, c.reasoning_output_tokens)?;
        let price = cost.as_f64().filter(|v| *v >= 0.0);
        let add_cost = |previous: Option<f64>| {
            let sum = (if first { 0.0 } else { previous? }) + price?;
            sum.is_finite().then_some(sum)
        };
        self.reported_cost_usd = add_cost(self.reported_cost_usd);
        self.provider_cost_usd = if billed { add_cost(self.provider_cost_usd) } else { None };
        self.steps += 1;
        Some(())
    }
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct Turn {
    init_line: usize,
    result_line: Option<usize>,
    outcome: &'static str,
    #[serde(skip_serializing_if = "Option::is_none")]
    operation: Option<&'static str>,
    usage: Usage,
}

/// Multiple prompt settlements in one recording. Line ranges delimit ownership,
/// including an unfinished final prompt and requests with no tool calls.
#[derive(Default)]
pub(super) struct Turns(Vec<Turn>);

impl Turns {
    pub fn active(&self) -> bool {
        self.0.last().is_some_and(|t| t.result_line.is_none())
    }

    pub fn begin(&mut self, line: usize) -> Option<()> {
        if self.active() || self.0.len() >= itl_local::MAX_RECORDS { return None; }
        self.0.push(Turn { init_line: line, result_line: None, outcome: "unknown", operation: None, usage: Usage::default() });
        Some(())
    }

    pub fn operation(&mut self, operation: &'static str) -> Option<()> {
        self.0.last_mut()?.operation = Some(operation);
        Some(())
    }

    pub fn usage(&mut self) -> Option<&mut Usage> {
        if !self.active() { return None; }
        Some(&mut self.0.last_mut()?.usage)
    }

    /// Work between two prompts, such as compacting a resumed conversation before its next request.
    pub fn between(&mut self, line: usize) -> Option<&mut Usage> {
        // A settled prompt cannot receive charges for preparing its successor.
        if !self.active() { self.begin(line)?; }
        self.usage()
    }

    pub fn end(&mut self, line: usize, outcome: &'static str) -> Option<()> {
        if !self.active() { return None; }
        let t = self.0.last_mut()?;
        t.result_line = Some(line);
        t.outcome = outcome;
        Some(())
    }

    pub fn finish(&self, root: &mut serde_json::Map<String, Value>) -> Option<&'static str> {
        if self.0.len() == 1 {
            root.insert("usage".into(), serde_json::to_value(&self.0[0].usage).ok()?);
            if let Some(op) = self.0[0].operation { root.insert("operation".into(), op.into()); }
        } else {
            root.insert("turns".into(), serde_json::to_value(&self.0).ok()?);
        }
        Some(self.0.last()?.outcome)
    }
}
