# Install itl

`itl` records the checks behind a change, so that you can find them again and see which commit they support. The history stays on your machine.

This is an early version for Linux. You build it from source, and it changes often. Hand this page to an agent working in your project, or follow it yourself.

## Build it

You need this once per machine, with Git 2.43, [Rust](https://rustup.rs) 1.89 and a C compiler, or later versions.

```sh
git clone --depth 1 --filter=blob:none --sparse --branch develop https://github.com/pilifs/in-the-loop ~/.cache/itl-source
cd ~/.cache/itl-source
git sparse-checkout set engine
cargo install --locked --path engine/cli
itl version
```

The download is under 40 MB, and the build takes about a minute. Warnings are fine, including one about Python. If the shell doesn't find `itl`, add `~/.cargo/bin` to your `PATH`.

## Set up your project

Return to your project's folder first. The build commands above leave you in `~/.cache/itl-source`.
Run this in your project, then follow the list it prints.

```sh
itl init
```

It adds `.itl/README.md` and `.itl/project.toml` if missing. It changes no other file and commits nothing. Teammates without `itl` can work as before.

## Update or remove it

To update, repeat the build. If you still have the previous source folder, choose a fresh path for both `git clone` and `cd`.

To remove the program from your machine, run `cargo uninstall itl`. You can leave the project files in place.
If the team also wants to undo setup, review the setup commit and remove only the files and guide reference it added.
Other files in `.itl/` can contain shared questions, examples and tests.

Uninstalling leaves your private history in `~/.local/state/itl` (or `$XDG_STATE_HOME/itl` if configured). That folder holds the history of every project.
