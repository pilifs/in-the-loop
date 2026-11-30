# Commons CLI help columns

## Apache Commons CLI #443

Printing help for short options should leave a full padding gap after the Options header and align the version beneath Since. Compare the merge base `340b50c30ef3774403518e4210c17bbf61572635` to the submitted head `b263d66d990f30200ed9e647f7f227d9db784330`. [Open PR](https://github.com/apache/commons-cli/pull/443) · [Pinned comparison](https://github.com/apache/commons-cli/compare/340b50c30ef3774403518e4210c17bbf61572635...b263d66d990f30200ed9e647f7f227d9db784330)

Use setup request `verification/setups/pr-commons-cli-443-4dde07de0306/request.json`. Compile the complete original CLI source on each pin. Read both the header and option row after the public print call.

| Claim | History | Expected parent and head | Independent basis |
|---|---|---|---|
| alignment · Intent | One short option with a version and left padding 3. Read the zero-based offsets of Since in the header and the version in the row. | [8, 8] and [10, 10] | The Options header is seven characters. Three padding spaces put the version field at column 10. The old option prefix is five characters. |
| padding · Variation | Change only left padding from 3 to 4. | [10, 10] and [11, 11] | Four spaces follow the seven-character header. The old prefix grows from five to six characters. |
| wide · Control | Use the option -n,--number and left padding 3. | [17, 17] and [17, 17] | The prefix occupies 14 characters including leading padding. It is already wider than the header. |
| version · Challenge | Replace the short version with a longer one, holding the short option and left padding 3 fixed. | [8, 8] and [10, 10] | Version width may move Description, but it cancels from the horizontal position of Since. |

A different offset on either line refutes the corresponding registered prediction. The full public formatting property remains an obligation beyond the measured examples.
