# Keep every JVM default charset opaque until the builder replaces it

On the pinned Temurin 21 image the native checker can follow a builder that creates an encoder from any default and then replaces it. Inspecting the default encoder still leaves the claim open. Local checks recovered the three proofs in VF-212 through VF-210 and reproduced the VF-209 counterexample on all 60 defaults.

- [default_charset.rs](../../../../lib/src/bmc/default_charset.rs)
- [observed.rs](../../../../lib/src/bmc/observed.rs)
- [jimage.rs](../../../../lib/src/jimage.rs)
- [claims.rs](../../../../lib/tests/claims.rs)
- [Defaults.java](../../../../lib/tests/fixtures/claims/claims/Defaults.java)

```json
{
  "evidence": {
    "lib/src/bmc/default_charset.rs": "88b9ce2bb65df281ea7730388f00157d97a1fa1d72184f7e75afe91c2eea1563",
    "lib/src/bmc/observed.rs": "8cf2a3274096d858f92b059135307f7e94fa55b47eeb9fcdca6ba5268b8a5865",
    "lib/src/jimage.rs": "9f5dcf0f5f44f29f4fcd6b1eafbfdfcf187ea68ac08420d6ec5205e633328233",
    "lib/tests/claims.rs": "d74b61d8a5bce76e45d5c00d5539db37ed9171f648c5645d76e17afe8e282c71",
    "lib/tests/fixtures/claims/claims/Defaults.java": "d2f6d3d8f3dd0235d0b73bac8629d464aad782381122a3c6eda0adec9c07bb0b"
  },
  "id": "replace-startup-encoder",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "On the pinned Temurin 21 image the native checker can follow a builder that creates an encoder from any default and then replaces it. Inspecting the default encoder still leaves the claim open. Local checks recovered the three proofs in VF-212 through VF-210 and reproduced the VF-209 counterexample on all 60 defaults.",
  "title": "Keep every JVM default charset opaque until the builder replaces it"
}
```
