# Install itl

`itl` records the checks behind a change, so that you can find them again and see which commit they support. The history stays on your machine.

This is an early version for Linux. You build it from source, and it changes often. Hand this page to an agent working in your project, or follow it yourself.

## Build it

You need this once per machine, with Git 2.43, [Rust](https://rustup.rs) 1.89 and a C compiler, or later versions.

If you are an agent and something is missing, ask the user before you install or update it, or change their shell's settings. Say what that changes. The Rust installer, for example, also edits the shell's startup files. Offer both ways: you do it for them, or they do it themselves and then ask you to start this page again.

```sh
git clone --depth 1 --filter=blob:none --sparse --branch develop https://github.com/pilifs/in-the-loop ~/.cache/itl-source
cd ~/.cache/itl-source
git sparse-checkout set core/engine
cargo install --locked --path core/engine/cli
cd -
itl version
```

The download is under 40 MB, and the build takes about a minute. Warnings are fine, including one about Python. If the shell doesn't find `itl`, add `~/.cargo/bin` to your `PATH`.

## Set up your project

Run this in the project, then follow the list it prints.

```sh
itl init
```

It adds `.itl/README.md` and `.itl/project.toml` if missing. It changes no other file and commits nothing. Teammates without `itl` can work as before.

## Update or remove it

To update, run `git pull` in `~/.cache/itl-source`, then repeat `git sparse-checkout set core/engine` before the `cargo install` line.

To remove the program, first run `itl agents off` in each project where `itl agents` says it is on. That takes itl's hook out of the settings of your agents. Then run `cargo uninstall itl` and delete `~/.cache/itl-source`. Projects can keep their `.itl/` files, because nothing needs them. To take the setup out of a project too, revert the commit that added it. Don't delete all of `.itl/`, which can also hold shared questions, examples and tests.

Your recorded history stays in `~/.local/state/itl`, or in `$XDG_STATE_HOME/itl` if you set that. It covers every project.
