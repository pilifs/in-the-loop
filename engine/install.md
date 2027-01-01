# Install itl

For a new installation, follow the [current install page](../core/engine/install.md).

## Update or remove it

If you already have a sparse checkout, update it and select the new engine path before installing.

```sh
cd ~/.cache/itl-source
git pull
git sparse-checkout set core/engine
cargo install --locked --path core/engine/cli
```

See [update or removal instructions](../core/engine/install.md#update-or-remove-it).
