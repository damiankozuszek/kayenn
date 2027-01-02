=== main-window | The main window | menu start project list interface
> The list of everything in the project, with the menus that open all the other windows.

The main window opens first, also after a double click on a project file. Its title shows the name of the project. All other windows belong to it: they stay above it, and one click on the taskbar minimises or restores them together.

## The menus {#menus where general}
- {Plik} – new project, opening, saving, {Przykłady}, {Informacje o projekcie…}, {Otwórz w edytorze tekstu}, {Drukuj…} and {Opcje…}.
- {Edycja} – undo and redo of changes to the project.
- {Widok} – the [console](console).
- {Obciążenia} – the windows of the [code loads](code-loads), the [own loads](own-loads) and {Ostatnio dodane…}. A check mark means that the window is open.
- {Obliczenia} – a new [calculation](calc-window).
- {Język} – the language of the interface. It changes at once, without a restart.
- {O programie} – the version, updates and the assumptions of the calculations.

![Menus of the main window](menus)

## Windows do not block each other {#windows concept general}
The code loads, the map, a calculation and the print preview can be open at the same time, also on several monitors. Only short questions wait for an answer.

## Undo and redo {#undo howto undo}
Ctrl+Z undoes and Ctrl+Y (or Ctrl+Shift+Z) redoes in every window. Each window has its own history: the project, the form of the code loads, the own loads, the database of materials and every calculation. During typing Ctrl+Z first undoes the text entered in that field.

After a return to the saved state the program no longer asks about saving.

=== cases | Cases, groups and viewports | card group order number printed working duplicate rename recent
> Loads and calculations added to a project are shown as cards. This page describes their editing, ordering, numbering and grouping.

![An expanded card with its model and report](main-card)

## The card of a case {#card where cases}
Expand a card with the arrow on its left side. Inside are the 3D preview, the switches of the view and the report.

- **{Edytuj}** opens the case in its own panel. {Zakończ edycję} puts the changes into the project; the window for adding new loads works independently.
- **{Duplikuj}** makes a copy below, **{Usuń}** removes the case.
- **Double click on the name** renames it.
- **Click on a dimension** in the preview changes that dimension of the building.

The preview reacts to the wheel only after it has been clicked; before that the wheel scrolls the list.

![Cases in groups; one is a working case, not printed](cases-groups)

## Order of the cases {#order howto cases groups}
Drag a case by the handle ⠿. Dragging up or down changes the order; dragging to the right puts the case into the group above, or into a new group; dragging to the left takes it one level up.

Cases are numbered by their place: 1, 2, and 2.1, 2.2 inside a group.

## Select and group several cases {#groups howto cases groups}
Click selects a case, Ctrl+click adds one, Shift+click selects a range. Then right-click and choose the command that makes a group, or drag all of them to the right. {Usuń zaznaczone} removes all the selected ones.

Right click on the header of a group lets you rename it, add a subgroup, ungroup it, or remove it with its cases.

## Printed and working cases {#printed concept cases report}
Every case and every group has the box „printed”. A case without it stays in the project but is not printed, and its number receives a letter: 2.1 is followed by 2.1A. The numbering of the printout therefore has no gaps.

## Several views of one case {#viewports howto cases view3d}
Right-click the preview of an expanded card and choose {Duplikuj} to create another view of the same case. Each view has its own direction and switches, and each goes to the printout. The dashed frame shows the part that will be printed.

## Use a case again {#recent way cases snow wind imposed own}
The button {Ostatnio dodane} above the list shows the last 12 cases added in any project, as cards with their models. {Dodaj} copies the case to the present project and recalculates it for its location, altitude and zones.

![Recently added cases with the button {Dodaj}](recent)

## Numbering {#numbering ref cases report}
The number follows from the place on the list and changes with the order. Cases left out of the printout take the number of the preceding printed case with a letter, so that the numbers in the report are consecutive.

^ Examples of numbering
| Position | Number |
| --- | --- |
| second item on the main level | 2 |
| first case of a group numbered 2 | 2.1 |
| working case after case 2.1 | 2.1A |
| working case before the first printed one in group 2 | 2.0A |
| first case in a working group after item 1 | 1.1A |

The same numbers identify the cases in commands, for example `EXPAND 2.1`.

=== location | Location and load zones | map address plot altitude zone site coordinates
> The location of the structure determines the snow zone, the wind zone and the altitude for the whole project.

![The map with the snow zones](map)

## Set the location {#set howto location snow wind}
Open {Plik → Informacje o projekcie…} and click {Wybierz na mapie…}. Then find the place in one of three ways:

1. click the map,
2. type an address ({Adres}),
3. type the cadastral plot ({Działka}): the name of the precinct and the number of the plot, or the full identifier.

Confirm with {Zatwierdź lokalizację}. The zones and the altitude pass to all the cases of the project and to both windows of the code loads.

![Project information with the location](projectinfodialog)

## Zones and altitude typed by hand {#manual howto location snow wind}
The zone and the altitude A can be changed in the form of the snow or wind load. A value different from the one of the map is marked in red with a note. {Przywróć} brings back the values of the map.

## Where the zones come from {#source algo location snow wind}
The boundaries were digitised from Fig. NB.1 of PN-EN 1991-1-3 and Fig. NA.1 of PN-EN 1991-1-4, so they are exact to about 3–5 km. Near a boundary the program warns you; for snow the National Annex (NB1.7) allows the mean value of both zones within a belt of 10 km ; it is obtained by choosing the zone manually.

The altitude comes from the Copernicus terrain model through the Open-Meteo service, the map from OpenStreetMap, the plots from the Polish service ULDK. Check the altitude in hilly terrain, because the model of the terrain has a coarse grid.

## Influence on the loads {#influence concept location snow wind}
^ Quantities determined by the location
| Datum | Snow | Wind |
| --- | --- | --- |
| zone | ground load $s_k$, Table NB.1 | basic velocity $v_{b,0}$ and pressure $q_{b,0}$, Table NA.1 |
| altitude A | $s_k$ in zones 1, 3 and 5; coefficient of variation in Annex D | $v_{b,0}$ above 300 m in zones 1 and 3 |
| coordinates | – | – |

The terrain category and the exposure of the roof are not determined from the map. They depend on the surroundings of the building and have to be assessed by the designer. The relations are given in [Snow load](algo-snow#ground) and [Wind load](algo-wind).

=== report | Report and printout | print pdf word odt export header
> The report collects the printed cases with their pictures, tables and assumptions; print it, save it as PDF, or edit it in a text editor.

## Print or save as PDF {#print howto report}
Choose {Plik → Drukuj…} (Ctrl+P). The preview shows the whole document; from it the report can be printed directly or through the PDF printer of the system. The command `PRINT file.pdf` writes the PDF at once.

The name of the project is in the header of every page. Set it in {Plik → Informacje o projekcie…}.

![Pages of a finished printout](printout)

## Edit the report in a text editor {#edit howto report}
Choose {Plik → Otwórz w edytorze tekstu} (Ctrl+E). The program saves the report as an `.odt` file and opens it in the default editor, where the data of the office, comments and signatures can be added.

## Put calculations into the report {#calc howto report results}
In the calculation window set the required view and choose {Plik → Dodaj do raportu}. Every call adds one picture with its table and description. The calculation has to be saved in the project first.

## Contents of the report {#content concept report}
- **Code loads** – the data, the formulas with the values put in, the tables of results with the clauses of the code, and the pictures of the model.
- **Own loads** – each item with its calculation, its source and the total.
- **Calculations** – the chosen view, the largest values, the combinations, and the table of assumptions with the clause or publication each one comes from. What does not follow from a code is marked as an assumption of the author of the program.

All the loads listed by the program are characteristic values, without partial factors γ and combination factors ψ. Design values appear only in the combinations of a calculation.

## Recommended content of a finite element report {#checklist concept report results}
A calculation by the finite element method can be reviewed only if the report documents the assumptions as well as the results. The following views are recommended.

^ Views worth adding to the report
| View | Purpose |
| --- | --- |
| model with supports and numbers of elements | geometry and boundary conditions |
| real sections and thicknesses | verification of the data entered |
| mesh | assessment of the accuracy |
| every load case with its legend | verification of the loads |
| reactions with their sums | equilibrium with the applied load |
| deformation in the characteristic combination | assessment of the behaviour and the deflection |
| envelopes of internal forces | basis of the design |
| reinforcement or utilisation maps | result of the design |

The table of assumptions added by the program gives the standard or publication on which each quantity is based.

=== view3d | The 3D view | rotate zoom pan cube camera model mouse
> Rotating, zooming and turning to a chosen side work the same in every 3D view of the program.

## Move around the model {#move howto view3d}
- **Rotate** – drag with the left button. A click without moving selects.
- **Pan** – drag with the middle button, or with the left one while holding Shift.
- **Zoom** – the wheel, towards the point under the cursor. That point also becomes the centre of the rotation.

In a calculation, a double click with the middle button fits everything that is visible into the window.

## The view cube {#cube howto view3d}
The cube in the top right corner turns the model. Click a face for a view square to it, an edge for a view between two faces, a corner for the isometric view. The house above the cube brings back the default view.

## What the views of loads show {#toggles where view3d snow wind}
![Snow on the roof, drawn to scale](codes-snow-3d)

The switches over the view turn on and off the loads, labels, dimensions of the zones, dimensions of the building and of the orography. The thickness of a layer is proportional to the load: for wind, red presses and blue pulls. A click on a dimension lets you change it.

## Problems with the display of 3D models {#engine howto view3d trouble}
The program draws 3D models with the graphics card. When the driver causes trouble, switch off {Rysuj modele 3D kartą graficzną (VTK)} in {Plik → Opcje…}, or use the command `RENDERER BASIC`. The simpler engine shows the same, only slower for large models.

=== console | The console and commands | command line keyboard typing script history
> Every function of the program is also available as a text command, which makes it possible to repeat and document the work.

## Type a command {#type howto console}
Typing can begin in any window, when no text field has the focus. The line appears in the bottom left corner with a list of matching commands. Tab completes the name, Enter runs it, Esc cancels.

Without arguments a command asks for them one by one. With arguments it runs at once:

```
PROJECTNAME House in Gdynia
FIELD s_L 12
CALCADD BAR 0;0;3 6;0;3
```

Arguments with spaces go in double quotes. ↑ and ↓ bring back earlier commands.

![The console with typed commands](console)

## Recording of actions as commands {#learn howto console}
Every action in the windows is written to the console as the command that does the same. Open the whole history with {Widok → Konsola}. `HELP` lists the commands, and `HELP` with a name (or a name followed by `HELP`) explains one of them.

Names of commands are the same in every language of the interface. They are all listed in [Commands](commands).

## Duration of the entries {#stay howto console options}
An entry fades after 10 seconds. `CONSOLE TIME 30` changes the time (0 – the entries stay), `CONSOLE LINES 5` the number of lines.

## Syntax {#syntax ref console}
^ Rules of writing commands
| Element | Notation |
| --- | --- |
| command and keywords | English, upper or lower case |
| separator of arguments | space |
| text containing spaces | in double quotes |
| coordinates of a point | `x;y;z` in metres |
| switch | `ON`, `OFF` |
| number of a case | as on the list: `3`, `2.1`, `2.1A` |
| last command again | Enter on an empty line |

A regular structure can be described with a short series of commands, for example two columns and a beam:

```
CALCADD BAR 0;0;0 0;0;4
CALCADD BAR 6;0;0 6;0;4
CALCADD BAR 0;0;4 6;0;4
```

=== options | Options and keyboard shortcuts | settings language colours color renderer theme preferences configuration
> Language, colours of the maps, the drawing engine and keyboard shortcuts.

![The options window](optionsdialog)

## Change the language {#language howto language options}
Choose the language in the menu {Język}. All open windows change at once. Names given by the user and the contents of the database of materials are not translated.

## Change the colours of the maps {#colours howto colours options results}
Choose {Plik → Opcje…}, or {Widok → Kolory map} in a calculation. There are two sets:

- **From white** – white is zero, shades of red are positive, shades of blue negative. The same shade means the same distance from zero.
- **Rainbow** – from blue for the smallest to red for the largest value.

You can also choose whether the colours and values grow together with the animation.

## Change the keyboard shortcuts {#shortcuts howto shortcuts options}
In {Plik → Opcje…} click {Edytuj skróty klawiaturowe}. The file opens in the text editor; each line joins keys with a command:

```
Ctrl+P, *PRINT
Ctrl+F9, *PROJECTNAME New name
ll, *LABLIST
```

A left side with „+” or a key F1–F12 is a shortcut; anything else is an abbreviation typed in the console. The change works as soon as you save the file, and mistakes are reported in the console. {Przywróć domyślne skróty klawiaturowe} goes back to the original file and keeps the previous one as `shortcuts.bak`.

The default ones are listed in [Keyboard shortcuts](shortcuts).
