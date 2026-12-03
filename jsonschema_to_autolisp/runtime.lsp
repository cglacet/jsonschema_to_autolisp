;;; ---------------------------------------------------------------------------
;;; Runtime helpers for JSON values converted to AutoLISP data.
;;;
;;; Objects are dotted alists with string keys. Arrays are lists.
;;; JSON true/false/null are the symbols 'true, 'false and 'null.
;;; Accessors return 'missing when a value or key is not available.
;;; ---------------------------------------------------------------------------

;|
  @Description Return T when X looks like a JSON object dotted alist.
  @Param x Any value.
  @Returns T or nil.
  @Remark Checks the first entry, so lookup stays O(1) before assoc.
|;
(defun jsc-object-p (x)
  (or (null x)
      (and (listp x)
           (listp (car x))
           (eq (type (caar x)) 'STR))))

;|
  @Description Read KEY from an object alist, propagating sentinels.
  @Param obj Object alist, 'null, or 'missing.
  @Param key String key.
  @Returns Value, 'null, or 'missing.
|;
(defun jsc-get (obj key / pair)
  (cond
    ((eq obj 'missing) 'missing)
    ((eq obj 'null) 'null)
    ((not (jsc-object-p obj)) 'missing)
    ((setq pair (assoc key obj)) (cdr pair))
    (T 'missing)))

;|
  @Description Read INDEX from an array list, propagating sentinels.
  @Param lst Array list, 'null, or 'missing.
  @Param index Integer index.
  @Returns Value, 'null, or 'missing.
|;
(defun jsc-at (lst index)
  (cond
    ((eq lst 'missing) 'missing)
    ((eq lst 'null) 'null)
    ((not (listp lst)) 'missing)
    ((not (eq (type index) 'INT)) 'missing)
    ((< index 0) 'missing)
    ((< index (length lst)) (nth index lst))
    (T 'missing)))

;|
  @Description Return T when X is a string.
  @Param x Any value.
  @Returns T or nil.
|;
(defun jsc-string-p (x)
  (eq (type x) 'STR))

;|
  @Description Return T when X is an integer or a real.
  @Param x Any value.
  @Returns T or nil.
|;
(defun jsc-number-p (x)
  (or (eq (type x) 'INT) (eq (type x) 'REAL)))

;|
  @Description Return T when X is an integer.
  @Param x Any value.
  @Returns T or nil.
|;
(defun jsc-integer-p (x)
  (eq (type x) 'INT))

;|
  @Description Return T when X is the JSON boolean true or false symbol.
  @Param x Any value.
  @Returns T or nil.
|;
(defun jsc-boolean-p (x)
  (or (eq x 'true) (eq x 'false)))

;|
  @Description Return T when X is the JSON null symbol.
  @Param x Any value.
  @Returns T or nil.
|;
(defun jsc-null-p (x)
  (eq x 'null))

;|
  @Description Return T when X is the accessor missing-value sentinel.
  @Param x Any value.
  @Returns T or nil.
|;
(defun jsc-missing-p (x)
  (eq x 'missing))
