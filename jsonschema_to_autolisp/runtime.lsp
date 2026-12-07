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

;| @Global
   Retourne `T` quand la valeur ressemble à un objet JSON (liste de paires).
   @Param valeur \<V\> : Toute valeur.
   @Returns \<T, nil\> `T` si la valeur est un objet, `nil` sinon.
|;
(defun jsc_object_p (valeur)
  (or (null valeur)
      (and (listp valeur)
           (listp (car valeur))
           (or (eq (type (caar valeur)) 'STR)
               (eq (type (caar valeur)) 'SYM))))
)

;| @Global
   Compare deux clés en acceptant chaînes et symboles.
   @Param cle_a \<String, Symbol\> : Première clé.
   @Param cle_b \<String, Symbol\> : Deuxième clé.
   @Returns \<T, nil\> `T` si les clés désignent le même nom, `nil` sinon.
|;
(defun jsc_key_equal (cle_a cle_b)
  (cond
    ((and (eq (type cle_a) 'STR) (eq (type cle_b) 'STR))
     (equal cle_a cle_b))
    ((and (eq (type cle_a) 'STR) (eq (type cle_b) 'SYM))
     (equal (strcase cle_a) (strcase (vl-symbol-name cle_b))))
    ((and (eq (type cle_a) 'SYM) (eq (type cle_b) 'STR))
     (equal (strcase (vl-symbol-name cle_a)) (strcase cle_b)))
    ((and (eq (type cle_a) 'SYM) (eq (type cle_b) 'SYM))
     (eq cle_a cle_b))
    (T nil)
  )
)

;| @Global
   Lit une clé dans un objet en propageant les sentinelles.
   @Param objet \<V, 'null, 'missing\> : Objet JSON à parcourir.
   @Param cle \<String, Symbol\> : Clé à lire.
   @Returns \<R, 'null, 'missing\> Valeur JSON associée à la clé.
|;
(defun jsc_get (objet cle / paire)
  (cond
    ((eq objet 'missing) 'missing)
    ((eq objet 'null) 'null)
    ((not (jsc_object_p objet)) 'missing)
    (T
     (while (and objet (not (jsc_key_equal cle (caar objet))))
       (setq objet (cdr objet)))
     (if (setq paire (car objet)) (cdr paire) 'missing))
  )
)

;| @Global
   Lit un index dans un tableau, comme nth mais sans erreur.
   @Param liste \<Array (list), 'null, 'missing\> : Tableau JSON à parcourir.
   @Param index \<Integer\> : Index entier à lire.
   @Returns \<R, 'null, 'missing\> Valeur JSON à l'index demandé.
|;
(defun jsc_nth (liste index)
  (cond
    ((eq liste 'missing) 'missing)
    ((eq liste 'null) 'null)
    ((not (listp liste)) 'missing)
    ((not (eq (type index) 'INT)) 'missing)
    ((< index 0) 'missing)
    ((< index (length liste)) (nth index liste))
    (T 'missing))
)

;| @Global
   Retourne `T` quand la valeur est une chaîne.
   @Param valeur \<V\> : Toute valeur.
   @Returns \<T, nil\> `T` si la valeur est une chaîne, `nil` sinon.
|;
(defun jsc_string_p (valeur)
  (eq (type valeur) 'STR)
)

;| @Global
   Retourne `T` quand la valeur est un entier ou un réel.
   @Param valeur \<V\> : Toute valeur.
   @Returns \<T, nil\> `T` si la valeur est un nombre, `nil` sinon.
|;
(defun jsc_number_p (valeur)
  (or (eq (type valeur) 'INT) (eq (type valeur) 'REAL))
)

;| @Global
   Retourne `T` quand la valeur est un entier.
   @Param valeur \<V\> : Toute valeur.
   @Returns \<T, nil\> `T` si la valeur est un entier, `nil` sinon.
|;
(defun jsc_integer_p (valeur)
  (eq (type valeur) 'INT)
)

;| @Global
   Retourne `T` quand la valeur est le symbole booléen true ou false.
   @Param valeur \<V\> : Toute valeur.
   @Returns \<T, nil\> `T` si la valeur est un booléen JSON, `nil` sinon.
|;
(defun jsc_boolean_p (valeur)
  (or (eq valeur 'true) (eq valeur 'false))
)

;| @Global
   Retourne `T` quand la valeur est le symbole null.
   @Param valeur \<V\> : Toute valeur.
   @Returns \<T, nil\> `T` si la valeur est null, `nil` sinon.
|;
(defun jsc_null_p (valeur)
  (eq valeur 'null)
)

;| @Global
   Retourne `T` quand la valeur est la sentinelle 'missing.
   @Param valeur \<V\> : Toute valeur.
   @Returns \<T, nil\> `T` si la valeur est absente, `nil` sinon.
|;
(defun jsc_missing_p (valeur)
  (eq valeur 'missing)
)

;| @Global
   Retourne `T` quand la valeur est absente : 'missing ou 'null.
   @Param valeur \<V\> : Toute valeur.
   @Returns \<T, nil\> `T` si la valeur est 'missing ou 'null, `nil` sinon.
|;
(defun opt_is_none (valeur)
  (or (eq valeur 'missing) (eq valeur 'null))
)

;| @Global
   Retourne `T` quand la valeur est présente.
   @Param valeur \<V\> : Toute valeur.
   @Returns \<T, nil\> `T` si la valeur n'est ni 'missing ni 'null, `nil` sinon.
|;
(defun opt_is_some (valeur)
  (not (opt_is_none valeur))
)

;| @Global
   Retourne une valeur de remplacement quand la valeur est absente.
   @Param valeur \<V\> : Valeur issue d'un accesseur.
   @Param defaut \<D\> : Valeur retournée si `valeur` est absente.
   @Returns \<V, D\> `valeur` si elle est présente, sinon `defaut`.
|;
(defun opt_or (valeur defaut)
  (if (opt_is_none valeur) defaut valeur)
)

;| @Global
   Retourne la valeur ou déclenche une erreur.
   @Param valeur \<V\> : Valeur issue d'un accesseur.
   @Param message \<String\> : Message d'erreur si la valeur est absente.
   @Returns \<V\> La valeur présente.
|;
(defun opt_expect (valeur message)
  (if (opt_is_none valeur)
    (vl-exit-with-error message)
    valeur
  )
)

;| @Global
   Remplace la sentinelle 'missing par `nil`.
   @Param valeur \<V\> : Toute valeur.
   @Returns \<V, nil\> `nil` si la valeur est 'missing, sinon la valeur.
|;
(defun jsc_nil_missing (valeur)
  (if (eq valeur 'missing) nil valeur)
)

;| @Global
   Remplace la sentinelle 'null par `nil`.
   @Param valeur \<V\> : Toute valeur.
   @Returns \<V, nil\> `nil` si la valeur est 'null, sinon la valeur.
|;
(defun jsc_nil_null (valeur)
  (if (eq valeur 'null) nil valeur)
)
