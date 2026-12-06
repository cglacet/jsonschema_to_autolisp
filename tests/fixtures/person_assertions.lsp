(setq p '(("name" . "Alice")
          ("age" . 42)
          ("active" . true)
          ("deletedAt" . null)
          ("code" . "ABC")
          ("address" . (("city" . "Paris") ("zip" . "75000")))
          ("office" . (("city" . "Lyon") ("zip" . "69000")))
          ("tags" . ("a" "b"))
          ("previousAddresses" .
            ((("city" . "Nice"))
             (("city" . "Lille"))))))

(if (not (equal (person->name p) "Alice")) (exit 1))
(if (not (= (person->age p) 42)) (exit 1))
(if (not (eq (person->active p) 'true)) (exit 1))
(if (not (eq (person->deleted_at p) 'null)) (exit 1))
(if (not (equal (person->code p) "ABC")) (exit 1))
(if (not (equal (person->address->city p) "Paris")) (exit 1))
(if (not (equal (person:address->city (person->address p)) "Paris")) (exit 1))
(if (not (equal (address->city (person->office p)) "Lyon")) (exit 1))
(if (not (equal (jsc_nth (person->tags p) 1) "b")) (exit 1))
(if (not (equal (address->city (jsc_nth (person->previous_addresses p) 0)) "Nice"))
  (exit 1))

; Missing keys, missing objects, and wrong container types all yield 'missing.
(if (not (eq (person->name '(("age" . 42))) 'missing)) (exit 1))
(if (not (eq (person->name nil) 'missing)) (exit 1))
(if (not (eq (person->name '("a" "b")) 'missing)) (exit 1))
(if (not (eq (person->name '((("name" . "Alice")))) 'missing)) (exit 1))
(if (not (eq (person->address->city 'missing) 'missing)) (exit 1))
(if (not (eq (jsc_nth (person->tags p) 9) 'missing)) (exit 1))
(if (not (eq (jsc_nth (person->tags p) -1) 'missing)) (exit 1))
(if (not (eq (jsc_nth (person->tags p) 1.0) 'missing)) (exit 1))
(if (not (eq (jsc_nth "not-an-array" 0) 'missing)) (exit 1))
(if (not (eq (jsc_nth 'missing 0) 'missing)) (exit 1))
(if (not (eq (jsc_nth 'null 0) 'null)) (exit 1))

; Null propagates through nested access.
(if (not (eq (person->address->city 'null) 'null)) (exit 1))

; Runtime type helpers.
(if (not (jsc_string_p "x")) (exit 1))
(if (jsc_string_p 1) (exit 1))
(if (not (jsc_number_p 1.0)) (exit 1))
(if (not (jsc_integer_p 1)) (exit 1))
(if (not (jsc_boolean_p 'false)) (exit 1))
(if (not (jsc_null_p 'null)) (exit 1))
(if (not (jsc_missing_p 'missing)) (exit 1))
(if (not (jsc_absent_p 'missing)) (exit 1))
(if (not (jsc_absent_p 'null)) (exit 1))
(if (jsc_absent_p 'false) (exit 1))
(if (not (equal (jsc_default 'missing "defaut") "defaut")) (exit 1))
(if (not (equal (jsc_default 'null "defaut") "defaut")) (exit 1))
(if (not (equal (jsc_default "valeur" "defaut") "valeur")) (exit 1))

; Explicit false stays false.
(setq inactive '(("active" . false)))
(if (not (eq (person->active inactive) 'false)) (exit 1))

; An explicitly empty array stays nil, not 'missing.
(setq empty-tags '(("tags")))
(if (not (null (person->tags empty-tags))) (exit 1))

(exit 0)
