=== commands | Commands | console command list syntax keyword all
> Every command of the program with its arguments.

Type a command in the line at the bottom left of any window. Without arguments it asks for them one by one. Names and keywords are the same in both languages; the use of the console is described in [Console](console).

@@commands

=== shortcuts | Keyboard shortcuts | keys keyboard hotkey ctrl mouse list
> Keys, mouse and the file in which the shortcuts can be changed.

## Default shortcuts {#list ref shortcuts}
@@shortcuts

## Change a shortcut {#change howto shortcuts options}
Choose {Plik → Opcje…} and {Edytuj skróty klawiaturowe}. A text file opens; one line is one shortcut, for example `Ctrl+F9, *PROJECTNAME`. A saved change works at once. The same place restores the default ones.

## Mouse in the calculation window {#mouse ref shortcuts draw view3d}
| Action | Result |
| --- | --- |
| drag with the left button | turns the model |
| drag with the middle button, or Shift and the left one | moves the view |
| wheel | zooms at the cursor |
| double click of the middle button | shows everything |
| Ctrl and drag | selects by a rectangle |
| right button | menu of the place |
| Esc | ends the tool, clears the selection |
| Ctrl+B, F11 | palette, full screen |

## Keys of the formula window {#formula ref shortcuts formula}
| Key | Result |
| --- | --- |
| `/` | fraction |
| `\`, Ctrl+`\` | square root, root of any degree |
| `^`, `_` | power, lower index |
| `'` | unit |
| `"` | comment |
| `:=` | definition of a variable |
| `=` | shows the value |
| Ctrl+G | Greek letter |

=== parameters | Design parameters | parameter settings cover diameter gamma limits keyword list
> All parameters of the design with their units and the words used in commands.

## Slabs and walls {#rc ref rc punching shear}
Command `CALCREINF`. Parameters are set for the selected plates, or for all.

@@params rc

## Beams and columns {#rcb ref rcbar}
Command `CALCBARREINF`.

@@params rcb

## Steel bars {#steel ref steel}
Command `CALCSTEEL`.

@@params steel

## Timber bars {#timber ref timber}
Command `CALCTIMBER`.

@@params timber

=== quantities | Quantities of the results | list results symbols units moment force stress meaning
> Every quantity that can be shown, its unit, and the word for the command CALCSHOW.

## Displacements {#disp ref results}
@@quants disp

## Plates {#shell ref results plate}
@@quants shell

The index of a moment is the direction of the stretched fibres: mx needs bars along x.

## Bars {#beam ref results bar}
@@quants beam bstate

## Solids {#solid ref results solid}
@@quants solid

## Reactions {#react ref results reaction}
@@quants react

## Contact, slip and cracks {#joint ref results contact bond crack}
@@quants touch slip crack

## Heat and water {#field ref results heat water}
@@quants field

## Maps of the design {#maps ref results rc rcbar steel timber}
@@maps rc rcb steel timber

=== files | Files and folders | file format kayenn settings folder location backup transfer another computer
> Where the program keeps projects, settings and results.

## The project file {#project ref files}
A project is one file `.kayenn` in the text format JSON. It contains the cases, the location, the models with their loads, and the printed report entries. Results of calculations are not in it; they are made again on another computer.

## User settings {#settings ref files options}
| System | Folder |
| --- | --- |
| Windows | `%APPDATA%\KAYENN` |
| macOS | `~/Library/Application Support/KAYENN` |
| Linux | `~/.config/KAYENN` |

| File | Contents |
| --- | --- |
| `settings.json` | options, the last used cases, the history of commands |
| `shortcuts.txt` | keyboard shortcuts |
| `materials_pl.txt` | the user's copy of the material database |
| `fem_cache` | results of calculations, up to 2 GB; the oldest disappear first |
| `map_cache` | pictures of the map |
| `errors.log` | unexpected errors |

## Move to another computer {#move howto files install}
Copy the `.kayenn` files. To transfer user-defined materials and shortcuts too, copy `materials_pl.txt` and `shortcuts.txt`.

=== faq | Questions and answers | faq problem help why does not work error strange result
> Explanations of the questions that arise most often when results are interpreted.

## Are the loads characteristic or design values? {#char concept codes combo}
Characteristic, always: without partial factors and without ψ, in every snow, wind, imposed and own load. The factors come only with the [combinations](combinations) in the calculation window.

## Why is the moment over the column so large? {#peak concept results plate mesh trouble}
A support at a point gives an infinite moment in theory, so a finer mesh gives a larger value. Use the reinforcement, which takes the value at the face of the column averaged over a strip, and not the peak of the map.

## Why does the sum of reactions differ from a hand calculation? {#sum howto reaction trouble}
Check whether the self weight is switched on, whether the combination has partial factors, and whether the loads are per area of the slope or of the plan. Show one load case instead of a combination.

## Why do two elements not work together? {#apart howto trouble mesh draw}
They must touch. Show the mesh: joined elements share nodes. A bar next to a plate, but not in it, is not joined. Parts with contact and bars with a hinge are separate on purpose.

## Why is a quantity missing from the list? {#missing howto results trouble}
The list shows only what the result contains. Plastic strain needs a material that yields, the crack width needs cracking, and maps of reinforcement are in the mode {Zbrojenie}.

## The reinforcement did not change after a correction {#stale howto rc trouble}
Click {Przelicz zbrojenie}. The design of slabs is repeated only on request, so that it does not slow down the work.

## The calculation takes very long {#slow howto analysis trouble mesh}
Solids and nonlinear options cost the most. Use a coarser mesh away from the important place, calculate the chosen combination only, and switch on cracking and large displacements at the end.

## Does the program send user data? {#privacy concept general}
No. Calculations run on the user's computer. The program asks the internet only for the map, the search of an address or parcel, the altitude of the place, and information about a new version.

## Is the program free? {#free concept general install}
Yes, also for commercial work. It has no paid version, no account and no licence key; the source code is public under the MIT licence.

## How can an error be reported? {#report howto general trouble}
Open [Issues on GitHub](https://github.com/damiankozuszek/kayenn/issues) and describe the steps taken and the expected result. A project file helps most; remove confidential data from it first.

## Why is the deflection smaller than measured on a real slab? {#defl concept results rc deflection trouble}
The static analysis uses the uncracked section and the short-term modulus. Cracking and creep increase the deflection of a reinforced concrete slab several times. The value to be compared with the limit is calculated in the [design of slabs](rc-plates#deflection).

## Why do the forces in columns differ from those calculated from tributary areas? {#columns-n concept results trouble}
Tributary areas assume simply supported spans. In a continuous slab the first internal supports receive more load and the edge supports less; in a two-span beam the middle support takes $1.25 q L$ instead of $q L$. The stiffness and the shortening of the columns also influence the distribution.

## Why does the sum of two results not equal the result of a combination? {#sumres concept combo nonlinear trouble}
Superposition applies to linear models only. With cables, contact, yielding or cracking each combination is solved separately.

## Why do results change slightly after the mesh is regenerated? {#change concept mesh results trouble}
A different arrangement of nodes gives a different approximation of the same solution. Differences of the order of a per cent are normal; larger ones indicate that the [mesh](mesh#study) is too coarse at the place considered.
