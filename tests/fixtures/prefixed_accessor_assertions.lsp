(setq p '(("name" . "Alice")))
(if (not (equal (schme_person->name p) "Alice")) (exit 1))
(exit 0)
