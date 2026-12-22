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

Run this in the project, then follow the list it prints.

```sh
itl init
```

It adds a short guide and a settings file in `.itl/`. It changes no other file and commits nothing. Teammates without `itl` can work as before.

## Update or remove it

To update, delete `~/.cache/itl-source` and build it again.

To remove the program, run `cargo uninstall itl`. In a project, delete `.itl/` and the line that points to it. Your recorded history stays in `~/.local/state/itl` until you delete it. That folder holds the history of every project.
