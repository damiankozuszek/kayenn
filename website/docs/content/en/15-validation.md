=== validation | Validation | verification accuracy comparison hand calculation test correct reliable error tolerance
> The results of the program are compared with independent calculations by other methods. The tolerances and all the differences are published.

## Method of validation {#how concept validation}
Each example is calculated twice: by the program and by a separate script that uses another method – the three-moment equation, series, the limit theorems, a conformal mapping, or the formulas of the code written from the beginning. The tolerance was set before the comparison. When a difference was larger, the cause was looked for; two errors of the program were found and corrected this way.

## Finite elements and design {#fem ref validation}
48 examples with 148 comparisons. The table gives for each example the comparison nearest to its tolerance.

@@validation

## Where the result is beyond the tolerance {#beyond limit validation cfd wind}
Three comparisons, all of them of the computed wind against the code at the normal accuracy:

- a cubic building – 10.95 % with the limit of 8 %,
- a tall building – 10.64 % with the limit of 8 %,
- a single column – 13.21 % with the limit of 10 %.

We left them in the table as they are. Treat forces from the wind simulation as accurate to about 10–15 %, and use a finer grid when it matters.

## Code loads {#codes ref validation codes snow wind imposed}
Snow, wind and imposed loads were compared with separate scripts written from the text of the standards: 635 comparisons, all within the tolerance. The tables and the graphs in the program were also compared row by row with the standards.

## Repeating the calculations {#repeat howto validation}
The scripts, the results and the full documents are in the folder `validation` of the [public repository](https://github.com/damiankozuszek/kayenn/tree/main/validation).

## Scope of the confidence {#meaning concept validation}
Agreement in the examples confirms that the equations are formulated and solved correctly within the range examined. It does not confirm that a particular model represents the structure, nor that the chosen method is appropriate to the problem. For this reason each new type of structure calls for its own check: a simplified scheme, a limit case with a known solution, or a second program.

^ Levels of verification
| Question | Who answers it |
| --- | --- |
| are the equations solved correctly? | the documents of this page |
| is the mesh sufficiently fine? | the user – [estimation of the error](mesh#study) |
| does the model correspond to the structure? | the designer |
| are the loads and the requirements complete? | the designer |

=== limits | What the program does not cover | limitations scope not included missing not checked unsupported assumptions responsibility
> This page summarises the phenomena and verifications that lie outside the scope of the program and remain the task of the designer.

## Code loads {#codes limit codes snow wind imposed}
- No neighbouring buildings (4.3.4), interference and vortex shedding.
- No snow on surfaces at a sharp change of height other than those described, and no drifts in valleys by B2, which the National Annex excludes.
- No bridges, scaffolding, traffic loads on slender structures, or the dynamic response of light towers.
- Procedure 2 (Annex C) and the charts of Annex D of the wind code are not used.

## The model {#model limit calc bar plate solid}
- Torsion of bars is free; warping and the bimoment are not followed.
- Materials are isotropic; timber and masonry as materials of plates have one stiffness in both directions.
- Plates have a constant thickness within one element.

## Analyses {#analyses limit analysis plastic stages large}
- No dynamics in time and no earthquake spectrum; only natural frequencies.
- No creep, shrinkage and consolidation in the stages of construction (creep and shrinkage are included in the deflection of concrete).
- No combination of large displacements with contact, slip or cracking.
- Concrete does not crush in the calculation with cracking.

## Design {#design limit rc rcbar steel timber}
- Connections are not designed: neither steel, timber nor concrete ones.
- No fatigue; fire only for concrete slabs and walls (tables) and timber.
- No masonry and aluminium design, no prestressed concrete.
- Only the first generation of Eurocodes with the Polish National Annexes.

Each page about design ends with its own list of items not verified.

## Responsibility {#who concept general}
The program calculates what the model says. The choice of the model, the loads and the code clauses belongs to the designer, and so does the check of the results.
