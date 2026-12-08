# ADR-0018: Rows are read structurally; derived parameters and widening are recorded, never silent

- **Status:** accepted
- **Date:** 2026-11-26

## Context

M1b turned author LaTeX into the canonical grammar with an ordered table of 46
rewrite rules, almost all of them regular expressions over the row text. Regexes
map spellings; they cannot restructure algebra. Measured on the lab corpus
(228 papers, 6,284 candidate rows) the table left 91 % of the rows outside the
grammar, and the residue was structural: a parenthesised sum under a
coefficient, a product three levels deep, a `\sum` whose body is a sum, a
quantifier tail that names a tuple or a range, a term whose coefficient is a
product of two parameters. Each needs the row's tree, not its characters.

Two of those are not spelling at all. The canonical `Term` carries one
coefficient (a number or one parameter name), and the canonical `Quantifier`
binds one letter over one declared family. `\lambda C_k z_k`, `d_k / T`,
`(i, j) \in A` and `i \in I \setminus \{1\}` have no exact spelling in the
grammar. Extending the term schema was decided against; the codec's own error
messages already name the way out ("introduce a scaled parameter", "declare a
ratio parameter", "bind each index over its own family").

## Decision

1. **A structural reader (`mining.ingest.row_canon`) joins the rule table as
   two rules, `row_exact` and `row_widened`.** It lexes one `align` row, parses
   the algebra by recursive descent, proves the row is a *linear* relation over
   the document's declared symbols, and re-emits it in the canonical spelling.
   Every step of `row_exact` is an algebraic identity (distribution, a sum of a
   sum, nested sums merged, a factor moved under a sum, a numeric denominator).
   A row it cannot prove (an undeclared symbol, two variables multiplied, a
   power, any token it has no rule for) is returned unchanged, so the parser
   refuses it by name exactly as before.

2. **A product or ratio of parameters is a derived parameter.** It is data, not
   structure. The reader names it deterministically (`lambda_x_C`, `n2_x_M`,
   `d_over_T`, `sum_p_M_m_H` for a parameter sum under a fraction bar,
   `val_T` for the numeric value of an index over `T`), uses it as the
   coefficient, and the normalizer appends its `%@ param ... :: derived: ...`
   line to the header. Each is one recorded rewrite (`derived_parameter`).
   The header stays opaque to every other rule.

3. **Widening is a rule of its own.** A binder over a restricted, scripted or
   combined set, a tuple, a range, and a tail condition the model has no field
   for are widened to the base families of the letters. This is the
   approximation `restricted_set_widen` already recorded; it is applied only by
   `row_widened`, so the provenance separates exact rows from widened ones.
   Three guards keep widening from producing a different statement:
   - a tail clause is dropped only when every name in it is a declared
     parameter, an index family, a bound letter or a plain word; a statement
     about a variable, or about a symbol nobody declared, is algebra and is
     never dropped;
   - widening that would make two sums over *different* source sets the same
     term is refused (a flow balance would become a tautology);
   - a letter is read as a number (`\sum_t t x_t`) only next to an explicit
     operator and only when this row binds it.

4. **The header may state index letters.** `%@ letter i over=I` is read by M1b
   and ignored by the codec. It tells the script rules which letters are
   indices when no binder in the row says so; a caller feeds it from whatever
   it knows about the paper (the lab: its deterministic index reader).

5. **A mixed chain is a conjunction.** `a = b \le c` and `a \le b \ge c` split
   into consecutive pairs, each with its own comparator, as same-direction
   chains already did. The codec refused them before; nothing about them is
   ambiguous.

6. **A coefficient the term cannot index is read from the referent's
   position.** A canonical coefficient is a bare parameter name whose indices
   are implied (the referent's, or the one letter in scope per family).
   `t_{k-1} x_{i,k}`, `n_{p} z_{p,q}` with two letters of one family in scope
   and a fixed element `t_{0} y_{i,k}` have no such reading. The parameter as
   seen from the referent is still data: it becomes a derived parameter over
   the referent's shape (`t_km1_on_x`). This is exact only while every index
   of the coefficient is one of the referent's own; see point 15 for the two
   cases that are not (amended `rewrite-2026.11.2`).

7. **Piecewise terms are rewritten where, and only where, that is exact.**
   `|e|`, `max(e_1, e_2)`, `min(..)` and an extremum over a binder have no
   canonical spelling beyond the single-term `|c x|`.
   - In a constraint, alone on the convex side of one inequality, they are a
     conjunction: `|e| \le b` is `-b \le e \le b`, `max(e_1, e_2) \le b` is
     the mixed chain `e_1 \le b \ge e_2`, `\max_{i} e_i \le b` quantifies
     the inequality over `i`. An equation with an extremum, or the non-convex
     side, is refused.
   - In an objective that is minimised (or the mirror cases), the term is
     replaced by an explicit auxiliary variable with its defining
     inequalities (`u \ge e`, `u \ge -e`): the standard exact reformulation.
     The variable is a *derived variable* (`aux_<row>_<n>`, role `auxiliary`,
     `derived_variable` rewrite) and its rows follow the objective row under
     tags `<row>_aux<n>_<k>`. A symbolic weight is taken to be non-negative,
     and the variable's description says so. The model that results is
     equivalent to the paper's, not identical to it: it has variables and rows
     the paper does not write, each marked as derived.

8. **Cardinalities and index values are data.** `|S|` over an index family
   (or a labelled or indexed subset) is the derived parameter `card_S`; an
   index letter used as a number next to an explicit operator, in a row that
   binds it, is `val_T`.

9. **In an objective, a `\sum` reaches the terms that need it.** An objective
   is a number, so a term with a free index letter is summed; it is bound by
   the nearest preceding sum that binds that letter
   (`\sum_{i,k} |a_{ik}| + |d_{ik}|`). This is a reading of the notation and
   is recorded as widening.

10. **`distribute_param` no longer fires behind a sign or a factor** (issue
   #67): `- M (1 - x)` became `- M - M x`. The structural reader handles those
   rows exactly.

11. **A case distinction of constants is data** (`rewrite-2026.11.1`). The
   rule `cases_groups` regroups `\begin{cases}` and brace-matrix blocks as
   `\casesof{value}{condition}...` before line breaks are dropped. The reader
   turns the block into one derived parameter `case_<row>_<n>` over the index
   letters its conditions name, when every branch value is free of variables
   and every condition tests index letters and declared data only (the node
   balance `= 1 if i = o, -1 if i = d, 0 otherwise`). A branch that holds a
   variable is a second constraint under another condition, and a condition
   in words (`0 if activity a is maintained`) defines what a variable means:
   both are left to the parser, which refuses them.

12. **A family and a symbol may share a name.** Papers write the periods
   `\mathcal{T}` and the horizon `T`, the time index `t` and the times
   `t_{e,a}`. The canonical model keeps families and symbols in separate
   name spaces, so M1b now does too (`DocContext.families`): in a binder the
   name is the set, between bars its size, as a term the symbol. A letter that
   names a *subscripted* symbol still binds when written bare.

13. **Two restrictions of one set are never widened into one.** The older
   rule `restricted_set_widen` rewrote `\delta^{-}(v)` and `\delta^{+}(v)`
   both to `\delta` before the reader saw them, so the reader's guard
   (point 5) had nothing to compare and a flow balance came out as
   `\sum x - \sum x = 0`. The rule now declines when the same summand is
   summed over two restrictions of one base; the reader then keeps the sets
   apart as their own families (`delta_minus`, `delta_plus`). Found by
   scanning promoted models for cancelling sums (lab
   `scripts/checks/cancelling_sums_check.py`): the hole dated from
   `rewrite-2026.09`.

14. **A sign above a symbol is part of its name.** `overset_base` dropped
   whatever stood above a base, which read `\overset{\leftarrow}{S}` and a
   tilde written as U+02DC as the plain letter. It now drops only annotations
   (words, a brace, an equation reference, anything above a relation). Left
   arrows, dots and breves are accents with their own suffix (`S_lvec`,
   `v_dot`); a sign the table does not know stays in place, so the row is
   refused instead of renamed.

15. **A coefficient that departs from its declaration, or from the referent,
   is a recorded departure** (`rewrite-2026.11.2`; amends point 6).
   - *Written against its declaration*: `v` is declared over `R` and the row
     writes `\sum_{p \in P} v_p x_p`, or `M` is declared with three indices
     and written `M_{i,s}`. Until now such a row was refused by name. The row
     is the evidence at hand: when every index is a letter the row binds, the
     coefficient becomes the derived parameter `v_idx_P` over the families
     the row binds those letters over. A letter nothing binds (a label,
     `f_{L}`) is still refused.
   - *An index from outside the referent*: `d_{i,j} \cdot y` under
     `\forall i, j` with `i` and `j` of one family. The term has no place for
     the two indices and the derived parameter over the referent's shape
     cannot hold them. `2026.11.0` produced it all the same and called the
     row exact, which it is not. The reading is kept, as a departure.

   Both make the row a `row_widened` one and are spelled out in the derived
   parameter's description, so a consumer can drop exactly these rows. The
   same reading applies to a parameter that stands alone as a term. A
   *variable* written against its declaration is never re-declared: two
   variables of one letter would be two unconnected nodes of the model, which
   is a statement about the model and not about its data.

   Callers that audit or repair declarations must see the mismatch, not the
   repair: `normalize_latex(..., redeclare=False)` leaves such symbols as
   written (the lab's declaration rules read shapes off those uses).

16. **An objective stated several times is read from the first statement
   that can be read.** `min Z = Z_1 + d Z_2 = \sum c x + d \sum e y` states
   one objective twice; when the first statement names undeclared parts, the
   next one that holds a variable is taken (never a trailing value).

17. **One letter for two variables is read from the header, never invented**
   (`rewrite-2026.11.3`). Papers reuse a letter (`x_{i,j}` chooses an arc,
   `x_{f,t}` a departure time). A variable is never re-declared by the reader
   (point 15), so the header must say that there are two: next to `x` it
   declares `x_idx_<families>`, and a use of `x` whose written indices the
   row binds over exactly these families is read as that variable. The
   reading is exact, because the declaration is the caller's statement and
   the reader only tells the two apart. Whether two forms of a letter are two
   variables or one variable with an index left out is evidence the caller
   weighs (lab ADR-0026, rule R9); without the declared sibling the row is
   refused as before.

18. **A product set as one name is read as the product, when the name names
   nothing** (`rewrite-2026.12.0`, rule `glued_product`). Publisher markup can
   set two symbols in one `<mi>`: `\mathit{My}_{p}` for `M y_p`. Read as one
   name, the run is refused as undeclared, or worse, a symbol table declares
   it as a parameter, and then the row parses with its variable gone. The
   rule reads the run as `M \cdot y_{p}` when all of this holds: the run is
   not declared and not bound and is not the base of a declared label variant;
   it is no Greek letter; exactly one split gives a declared *scalar parameter*
   followed by a declared *variable* that is not called `p` (the spelling of a
   prime: `W'` is `Wp`); the run stands in the algebra of a row, outside
   scripts, sets and quantifier tails. The rule runs before the rules that make
   names (Greek commands, primes, accents). Two parameters, a shaped parameter or two variables
   set together are left for the parser to refuse. Found by solving a
   translated model against the worked example of its paper (lab ADR-0029).

19. **A running sum is stated, not widened** (`rewrite-2026.12.1`, ADR-0019).
   A sum whose range ends or starts at another index of the row
   (`\sum_{q = 1}^{s}`, `\sum_{q = t + 1}^{T}`, `\sum_{q \le s}`) is written as
   a restricted sum, `\sum_{q \in \mathcal{S}, q \leq s}`, when the other index
   is an index letter over the same family. Before, it was taken over the
   whole family: a widening that changed every instance.

20. **The binder says what a sum runs over** (`rewrite-2026.12.2`, issue 68).
   The canonical model has no shadowing: a summed letter that carries the
   name of a quantified index *is* that index, and its sum then repeats one
   summand (`|S|` times `D_q`). Nothing refused such a row and nothing logged
   it. A printed row that names a letter both in a binder and in its tail is
   therefore read from the binder first, and the row settles each sum once
   its quantifiers are known (`_settle_binders`):

   - *Roles.* Before a "such that" (`:`, `\mid`, a bar that nothing closes)
     a binder names the letters it sums over; after it stands a condition. A
     letter that only the condition names is no letter of the sum when the
     row binds it or the summand does not use it (`\sum_{k \in K : j \in
     N_{k}}` under `\forall j` runs over `k`).
   - *Groups.* Letters that a tuple names together form one group
     (`(i, j) \in A`, and `i, j : (i, j) \in A`); every other letter is a
     group of its own, as it would be under a sum of its own
     (`\sum_{k \in K, a \in A}` is `\sum_{k \in K} \sum_{a \in A}`).
   - *The index of the row inside a group.* Where a group holds a letter the
     row does not bind, a letter of it that the row does bind is the index
     of the row: `\sum_{(i, j) \in A}` under `\forall j` runs over `i`. A row
     without a tail binds its free letters implicitly, and the same holds
     for a letter it uses outside the sum.
   - *The range of a summed letter.* Where the tail names every letter of a
     group, the sum has nothing else to run over and the letters are its
     own. A letter the row does not use outside its sums loses its
     quantifier: the tail only stated its range. A restriction the tail
     states between that letter and an index of the row moves into the sum
     (ADR-0019).
   - *A letter used twice.* A letter the row does use outside the sum keeps
     its quantifier, and the letter of the sum gets a name of its own (`i`
     becomes `ip`, or the next free name). This reading is exact; the others
     are recorded as widening.

   Further readings changed with it. Consecutive sums are no longer joined into
   one binder (`sum_merge`) when a binder other than the last states a
   condition: joined by a comma, the next binder read as part of that
   condition. The reader reads such sums nested, and an inner condition may
   name a letter of an outer sum. A chain in a binder (`i \le j \le n`) sums
   over the letter in the middle, restricted relative to the outer one;
   before, the first letter was bound. A set-builder clause in a tail
   (`\{ j \in N \mid j \neq o \}`) quantifies its letter; before, it was
   dropped as a condition and the letter stayed summed. A letter of a sum
   that follows a factor directly and precedes the comma of the tail
   (`q_{f, l} l, f \in F`) is a factor, the value of the index; an index
   letter next to a symbol is read as a value when the symbol carries that
   letter already. The codec refuses a binder letter that the row
   quantifies, so the ambiguous spelling cannot come back.

21. **A letter a row leaves free is bound over the family of its slots**
    (`rewrite-2026.12.3`, `free_letter_bound`). A printed row may use an
    index letter that neither its tail nor a sum binds: `d_{f, n, w} \le T
    \forall f \in F, n \in N` says nothing about `w`. Such a row parses, and
    its typed graph is intact, because every slot records its family. A model
    grounded from it is not: the grounder cannot say which elements `w` stands
    for and leaves the row out without a word, and inside a sum it sums over
    the letter, which the print does not say. Before, only a row without any
    tail got its quantifiers (`implicit_quantifier`), and only when every
    free letter had one family. The new rule runs after it and takes the rest:
    a tail that names some letters and not others, and a letter whose slots
    declare two families.

    - *What counts as a letter.* A name the header states as an index letter
      (`%@ letter w over=W`) or a binder of the document binds. A name that
      stands for one element is no letter: a declared parameter (`x_{i, n}`),
      the name of a family (`a_{k, S + 1}`, the last station), a name known
      only from index arithmetic (`d_{j, m + 1}`).
    - *The family.* The one the slots of the row declare for the letter.
      Where they declare two, the family the document itself states for the
      letter decides if it is one of them. A letter that stays undecided
      stays free.
    - *A coefficient keeps a letter free.* The canonical model keeps no
      indices on a coefficient: `c_{k} \cdot x_{w, i}` is read through the one
      index of the row that ranges over the family of `k`. A letter that
      would be a second index over the family of a subscripted coefficient
      is not bound, because the row would no longer parse.
    - *A letter a sum runs over stays with the sum.* The canonical model
      stores the families of a binder and not its letters, and pairs each
      family with the first free letter of that family in the summand
      (ADR-0016). In `\sum_{g \in F} y_{h, n}` the sum therefore runs over
      `h`. A quantifier for `h` would take the letter from the sum and leave
      a factor, the class of point 20. The first version of the rule did
      that in two rows of one paper; the lab's scan for such sums refused
      the corpus.
    - *No evidence for declarations.* The family comes from the declared
      shapes, so the quantifier says nothing about them. A caller that
      repairs declarations (`normalize_latex(redeclare=False)`) reads the
      binders of the normalized rows as evidence for shapes, and gets the
      row as printed. With the rule on in that mode, the lab's declaration
      rules took the new quantifiers for statements of the papers and
      moved families in a dozen symbol tables.
    - *Recorded.* The print states no range for the letter, so the row is
      stated for all elements where the paper may have meant some. Each
      firing is a rewrite of its own with the row before and after, and a
      caller counts it with the widenings.

    The rule cannot tell an index from a label that carries the name of an
    index letter (`t^{d}` for a departure time in a document that also sums
    over depots `d`). The symbol table decides that before a row is read, and
    a row misread there is completed in its misreading.

    Two readings changed with it. A spaced label word (`m i n`: MathML spaces
    the letters of a word) is a label even when `m`, `i` and `n` are index
    letters of the document; before, it was split into three indices. The
    implicit quantifier leaves a row with a tail of memberships (`x_{i, k}
    \le u, i \in I`) to the new rule: its `\qquad \forall` after such a tail
    turned the tail into algebra, and the row was lost.

## Consequences

- Rule table `rewrite-2026.12.3` (56 rules; `2026.12.2` had 55, `2026.11.3` had 54, `2026.11.0` had 52). On the lab corpus the rows that
  parse with their header rose from 9 % to 37 % with the lab's deterministic
  declarations (lab ADR-0026); the reader alone accounts for the first step,
  9 % to 18 %.
- A canonical document is a fixed point: the structural rules compare a row's
  spelling with the emitter's free choices removed and leave an equal row
  alone, and a document that already declares a derived parameter reuses it.
- Derived parameters appear in a model's parameter list. A consumer that counts
  or clusters parameters sees them; their description starts with `derived:`.
- Widened rows are weaker statements than their source, by construction of the
  guard never stronger in a way that merges terms. Whether a widened row counts
  as canonical for a given analysis is the caller's decision; the rewrite log
  carries what it needs to tell them apart.
- Label words (`min`, `max`, `arr`, ...) are a frozen lexicon inside the rule
  resource: with index letters declared in the header, `h_{min}` must not
  split into `m`, `i`, `n`.
