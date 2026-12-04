(setq p '((name . "Alice")
          (age . 42)
          (active . true)
          (deletedAt . null)
          (code . "ABC")
          (address . ((city . "Paris") (zip . "75000")))
          (office . ((city . "Lyon") (zip . "69000")))
          (tags . ("a" "b"))
          (previousAddresses .
            (((city . "Nice"))
             ((city . "Lille"))))))

(if (not (equal (person->name p) "Alice")) (exit 1))
(if (not (= (person->age p) 42)) (exit 1))
(if (not (eq (person->active p) 'true)) (exit 1))
(if (not (eq (person->deleted_at p) 'null)) (exit 1))
(if (not (equal (person->code p) "ABC")) (exit 1))
(if (not (equal (person->address->city p) "Paris")) (exit 1))
(if (not (equal (address->city (person->office p)) "Lyon")) (exit 1))
(if (not (equal (jsc_nth (person->tags p) 1) "b")) (exit 1))
(if (not (equal (address->city (jsc_nth (person->previous_addresses p) 0)) "Nice"))
  (exit 1))

; Les clés mixtes fonctionnent.
(setq mixed '(("name" . "Alice") (age . 42)))
(if (not (equal (person->name mixed) "Alice")) (exit 1))
(if (not (= (person->age mixed) 42)) (exit 1))

; Les symboles sont insensibles à la casse.
(setq uppercase '((NAME . "Alice")))
(if (not (equal (person->name uppercase) "Alice")) (exit 1))

; En cas de doublon, la première occurrence gagne.
(setq duplicates '((name . "First") ("name" . "Second")))
(if (not (equal (person->name duplicates) "First")) (exit 1))
(setq duplicates2 '(("name" . "First") (name . "Second")))
(if (not (equal (person->name duplicates2) "First")) (exit 1))

; Les chaînes restent sensibles à la casse, les symboles non.
(if (jsc_key_equal "name" "Name") (exit 1))
(if (not (jsc_key_equal "name" 'NAME)) (exit 1))

(exit 0)
