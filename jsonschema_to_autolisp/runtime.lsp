;;; ---------------------------------------------------------------------------
;;; Helpers d'exécution pour les valeurs JSON converties en données AutoLISP.
;;;
;;; Les objets sont des listes de paires avec des clés chaînes ou symboles.
;;; Les clés symboles sont recommandées : ((name . "Alice")).
;;; Les tableaux sont des listes.
;;; true/false/null sont les symboles 'true, 'false et 'null.
;;; Les accesseurs retournent 'missing quand une clé ou un index manque,
;;; ou quand une valeur ne peut pas être parcourue.
;;; ---------------------------------------------------------------------------

;|
  @Description Retourne T quand X ressemble à un objet JSON (liste de paires).
  @Param x Toute valeur.
  @Returns T ou nil.
  @Remark Vérifie la première entrée pour garder un coût constant avant assoc.
|;
(defun jsc_object_p (x)
  (or (null x)
      (and (listp x)
           (listp (car x))
           (or (eq (type (caar x)) 'STR)
               (eq (type (caar x)) 'SYM))))
)

;|
  @Description Compare deux clés en acceptant chaînes et symboles.
  @Param a Première clé.
  @Param b Deuxième clé.
  @Returns T si les clés désignent le même nom.
  @Remark Les symboles sont comparés sans tenir compte de la casse.
|;
(defun jsc_key_equal (a b)
  (cond
    ((and (eq (type a) 'STR) (eq (type b) 'STR))
     (equal a b))
    ((and (eq (type a) 'STR) (eq (type b) 'SYM))
     (equal (strcase a) (strcase (vl-symbol-name b))))
    ((and (eq (type a) 'SYM) (eq (type b) 'STR))
     (equal (strcase (vl-symbol-name a)) (strcase b)))
    ((and (eq (type a) 'SYM) (eq (type b) 'SYM))
     (eq a b))
    (T nil)
  )
)

;|
  @Description Lit KEY dans un objet, en propageant les sentinelles.
  @Param obj Objet (liste de paires), 'null, ou 'missing.
  @Param key Clé chaîne ou symbole.
  @Returns Valeur, 'null, ou 'missing.
  @Remark Accepte les clés chaînes et symboles équivalentes.
|;
(defun jsc_get (obj key / pair)
  (cond
    ((eq obj 'missing) 'missing)
    ((eq obj 'null) 'null)
    ((not (jsc_object_p obj)) 'missing)
    (T
     (while (and obj (not (jsc_key_equal key (caar obj))))
       (setq obj (cdr obj)))
     (if (setq pair (car obj)) (cdr pair) 'missing))
  )
)

;|
  @Description Lit INDEX dans un tableau, comme nth mais sans erreur.
  @Param lst Liste (tableau), 'null, ou 'missing.
  @Param index Index entier.
  @Returns Valeur, 'null, ou 'missing.
  @Remark Vérifie la liste, l'index entier et les bornes ; nth ne le fait pas.
|;
(defun jsc_nth (lst index)
  (cond
    ((eq lst 'missing) 'missing)
    ((eq lst 'null) 'null)
    ((not (listp lst)) 'missing)
    ((not (eq (type index) 'INT)) 'missing)
    ((< index 0) 'missing)
    ((< index (length lst)) (nth index lst))
    (T 'missing))
)

;|
  @Description Retourne T quand X est une chaîne.
  @Param x Toute valeur.
  @Returns T ou nil.
|;
(defun jsc_string_p (x)
  (eq (type x) 'STR)
)

;|
  @Description Retourne T quand X est un entier ou un réel.
  @Param x Toute valeur.
  @Returns T ou nil.
|;
(defun jsc_number_p (x)
  (or (eq (type x) 'INT) (eq (type x) 'REAL))
)

;|
  @Description Retourne T quand X est un entier.
  @Param x Toute valeur.
  @Returns T ou nil.
|;
(defun jsc_integer_p (x)
  (eq (type x) 'INT)
)

;|
  @Description Retourne T quand X est le symbole booléen true ou false.
  @Param x Toute valeur.
  @Returns T ou nil.
|;
(defun jsc_boolean_p (x)
  (or (eq x 'true) (eq x 'false))
)

;|
  @Description Retourne T quand X est le symbole null.
  @Param x Toute valeur.
  @Returns T ou nil.
|;
(defun jsc_null_p (x)
  (eq x 'null)
)

;|
  @Description Retourne T quand X est la sentinelle 'missing.
  @Param x Toute valeur.
  @Returns T ou nil.
|;
(defun jsc_missing_p (x)
  (eq x 'missing)
)
