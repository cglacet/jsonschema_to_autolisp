# jsonschema-to-autolisp

Generate a small, read-only AutoLISP accessor library from a JSON Schema.

The JSON itself is **not** parsed in AutoLISP. Another Python step converts JSON
into AutoLISP data structures; this project only generates named accessors over
that data. Validation is intentionally left to the JSON → AutoLISP conversion
step for now.

## Data contract

| JSON | AutoLISP |
|---|---|
| object | dotted alist: `(("name" . "Alice") ("age" . 42))` |
| array | list: `("a" "b")` |
| string | string |
| number | integer or real |
| `true` | `'true` |
| `false` | `'false` |
| `null` | `'null` |

Accessors add one sentinel: `'missing`, returned when a key is absent or when
the value cannot be navigated (for example, a string where an object was
expected). `'null` and `'missing` propagate through nested access:

```lisp
(address:city (person:address person)) ; "Paris", 'null, or 'missing
(jsc-at (person:tags person) 0)        ; first tag, 'null, or 'missing
```

## Install

```bash
python -m pip install -e .
```

Dependencies are `jsonschema` (schema checking) and `referencing` (`$ref`
resolution).

## Use

```bash
jsc2lsp person.schema.json -o person.lsp
```

or, without installing the entry point:

```bash
python -m jsonschema_to_autolisp person.schema.json -o person.lsp
```

By default the output contains a small `jsc-*` runtime and one accessor per
object property.

### Naming separator

```bash
jsc2lsp person.schema.json --separator : -o person.lsp   # default
jsc2lsp person.schema.json --separator _ -o person.lsp
jsc2lsp person.schema.json --separator=- -o person.lsp
```

| Separator | Accessor |
|---|---|
| `:` | `person:address:city` |
| `_` | `person_address_city` |
| `-` | `person-address-city` |

The separator is used between every word of a generated name, including
camelCase boundaries. The original JSON key is always preserved in the
`jsc-get` call.

`--no-runtime` omits the runtime helpers, for projects that load them
separately.

## Generated output

For a schema like:

```json
{
  "title": "Person",
  "type": "object",
  "properties": {
    "name": {"type": "string", "description": "Full name."}
  }
}
```

the generator emits:

```lisp
;;; Person
;;; --------------------------------------------
;|
  @Description Full name.
  @Param x Person object (alist), 'null, or 'missing.
  @Returns String, 'null, or 'missing.
  @Remark JSON property "name" of Person.
|;
(defun person:name (x)
  (jsc-get x "name"))
```

Doc comments follow the AutoLispExt convention (`@Description`, `@Param`,
`@Returns`, `@Remark`) and are placed immediately before each `defun`.

## Schema support

Currently supported:

- root schemas and `$defs` / `definitions`
- local `$ref` chains, including refs inside nested `$id` scopes
- `type`, `description`, `title`, `properties`
- inline object properties (given synthetic type names)
- arrays of primitives, inline objects, or `$ref` objects
- boolean and null unions
- scalar type definitions (used for documentation, no accessor emitted)

Not yet supported:

- validation predicates (planned as a separate emitter)
- `allOf` / `anyOf` / `oneOf` inheritance
- `prefixItems` / tuple validation
- external `$ref` fetching (only refs inside the same document are resolved)
- regex constraints

Empty arrays and empty objects both convert to `nil` in AutoLISP, so the two
cannot be distinguished from the value alone. Schema type information should
be used when that distinction matters. For the same reason, `jsc-at` assumes
its argument is an array and cannot reliably reject an object alist passed by
mistake.

## Test

```bash
python -m unittest discover -s tests
```

Runtime tests execute the generated code with [VeLisp](https://github.com/ten0s/velisp).
They are skipped unless a working binary is available:

```bash
VELISP=/path/to/velisp python -m unittest tests.test_runtime
```

## Layout

```text
jsonschema_to_autolisp/
  compiler.py   # JSON Schema -> small type graph, using jsonschema + referencing
  emitters.py   # one small emitter per output concept
  model.py      # TypeDef / Field
  naming.py     # separators, camelCase splitting, collision handling
  runtime.lsp   # jsc-get, jsc-at, sentinel/type helpers
  __main__.py   # CLI
```
