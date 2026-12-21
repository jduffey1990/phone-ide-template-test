`lower()` maps each character through its simple lowercase mapping, one character in, one character out.
`ß` is already lowercase, so it stays `ß`, while `'STRASSE'.lower()` is `'strasse'`, and the two strings differ.
`casefold()` applies Unicode case folding, a mapping designed for caseless matching: `ß` folds to `ss`, and the final sigma `ς` folds to `σ`, the same thing `Σ` folds to.

Rule of thumb: `casefold()` for comparing and keying, `lower()` for showing text to a person.
