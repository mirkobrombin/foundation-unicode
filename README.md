# unicode

Unicode 17 for Foundation programs: normal forms, case, graphemes, words, widths and what each
code point is.

- `NFC`, `NFD`, `NFKC` and `NFKD` return the normal forms of a text. Compare and store names in
  `NFC`.
- `Lower`, `Upper` and `Title` change case with the full rules, so `ß` becomes `SS` and a sigma that
  ends a word `ς`. `Fold` and `EqualFold` compare whatever the case, `FoldCode` for one code point,
  and `EachFold` lists every code point that has another form.
- `Graphemes` cuts a text into what a reader takes for characters, and `Words` into words.
  `NextGrapheme` and `NextWord` give one boundary at a time.
- `Width` counts the columns a text takes in a terminal, and `Fit` cuts it to a number of them
  without breaking a character.
- `Category`, `Script` and `ScriptTag` describe a code point, and `FindScript` finds a script by name. `IsLetter`, `IsMark`, `IsNumber`,
  `IsPunctuation`, `IsSymbol` and `IsSeparator` answer the usual questions.
- `Codes`, `CodeAt` and `FromCodes` go between texts and code points.

The rules of single languages, such as the dotless i of Turkish, are not applied.

## Use

```
dependency unicode ^0.1.0 registry foundation
```

```foundation
import unicode

fn sameName(left String, right String) bool {
    unicode.EqualFold(unicode.NFKC(left), unicode.NFKC(right))
}

fn column(value String) String {
    unicode.Fit(value, 20)
}
```

The tests run the normalization, grapheme and word tests of the Unicode standard and compare case
and categories with Python. `python3 main.py DIRECTORY` in `gen/` writes the tables from the files
of the character database.

## License

MIT OR Apache-2.0. The data comes from the Unicode character database, under the
[Unicode license](https://www.unicode.org/license.txt).
