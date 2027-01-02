=== main-window | The main window | menu start project list interface
> The list of everything in the project, with the menus that open all the other windows.

The main window opens first, also when you double-click a project file. Its title shows the name of the project. All other windows belong to it: they stay above it, and one click on the taskbar minimises or restores them together.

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
You can keep the code loads, the map, a calculation and the print preview open at the same time, also on several monitors. Only short questions wait for an answer.

## Undo and redo {#undo howto undo}
Ctrl+Z undoes and Ctrl+Y (or Ctrl+Shift+Z) redoes in every window. Each window has its own history: the project, the form of the code loads, the own loads, the database of materials and every calculation. While you type, Ctrl+Z first takes back the typing in that field.

When you undo back to the saved state, the program no longer asks about saving.

=== cases | Cases, groups and viewports | card group order number printed working duplicate rename recent
> Every load or calculation added to the project becomes a card; here is how to open, edit, order and group the cards.

![An expanded card with its model and report](main-card)

## The card of a case {#card where cases}
Expand a card with the arrow on its left side. Inside are the 3D preview, the switches of the view and the report.

- **{Edytuj}** opens the case in its own panel. {Zakończ edycję} puts the changes into the project; the window for adding new loads works independently.
- **{Duplikuj}** makes a copy below, **{Usuń}** removes the case.
- **Double click on the name** renames it.
- **Click on a dimension** in the preview changes that dimension of the building.

The preview reacts to the wheel only after you click it; before that the wheel scrolls the list.

![Cases in groups; one is a working case, not printed](cases-groups)

## Put the cases in order {#order howto cases groups}
Drag a case by the handle ⠿. Dragging up or down changes the order; dragging to the right puts the case into the group above, or into a new group; dragging to the left takes it one level up.

Cases are numbered by their place: 1, 2, and 2.1, 2.2 inside a group.

## Select and group several cases {#groups howto cases groups}
Click selects a case, Ctrl+click adds one, Shift+click selects a range. Then right-click and choose the command that makes a group, or drag all of them to the right. {Usuń zaznaczone} removes all the selected ones.

Right click on the header of a group lets you rename it, add a subgroup, ungroup it, or remove it with its cases.

## Printed and working cases {#printed concept cases report}
Every case and every group has the box „printed”. A case without it stays in the project but does not go to the printout, and its number gets a letter: after 2.1 comes 2.1A. So the numbers on the printout have no gaps.

## Several views of one case {#viewports howto cases view3d}
Right-click the preview of an expanded card and choose {Duplikuj} to get another view of the same case. Each view has its own direction and switches, and each goes to the printout. The dashed frame shows the part that will be printed.

## Use a case again {#recent way cases snow wind imposed own}
The button {Ostatnio dodane} above the list shows the last 12 cases you added in any project, as cards with their models. {Dodaj} copies the case to the present project and recalculates it for its location, altitude and zones.

![Recently added cases with the button {Dodaj}](recent)

=== location | Location and load zones | map address plot altitude zone site coordinates
> One place on the map sets the snow zone, the wind zone and the altitude for the whole project.

![The map with the snow zones](map)

## Set the location {#set howto location snow wind}
Open {Plik → Informacje o projekcie…} and click {Wybierz na mapie…}. Then find the place in one of three ways:

1. click the map,
2. type an address ({Adres}),
3. type the cadastral plot ({Działka}): the name of the precinct and the number of the plot, or the full identifier.

Confirm with {Zatwierdź lokalizację}. The zones and the altitude pass to all the cases of the project and to both windows of the code loads.

![Project information with the location](projectinfodialog)

## Zones and altitude typed by hand {#manual howto location snow wind}
You can change the zone and the altitude A in the form of the snow or wind load. A value different from the one of the map is marked in red with a note. {Przywróć} brings back the values of the map.

## Where the zones come from {#source algo location snow wind}
The boundaries were digitised from Fig. NB.1 of PN-EN 1991-1-3 and Fig. NA.1 of PN-EN 1991-1-4, so they are exact to about 3–5 km. Near a boundary the program warns you; for snow the National Annex (NB1.7) allows the mean value of both zones within a belt of 10 km – set it by choosing the zone by hand.

The altitude comes from the Copernicus terrain model through the Open-Meteo service, the map from OpenStreetMap, the plots from the Polish service ULDK. Check the altitude in hilly terrain, because the model of the terrain has a coarse grid.

=== report | Report and printout | print pdf word odt export header
> The report collects the printed cases with their pictures, tables and assumptions; print it, save it as PDF, or edit it in a text editor.

## Print or save as PDF {#print howto report}
Choose {Plik → Drukuj…} (Ctrl+P). The preview shows the whole document; from there you print or choose the PDF printer of the system. The command `PRINT file.pdf` writes the PDF at once.

The name of the project is in the header of every page. Set it in {Plik → Informacje o projekcie…}.

![Pages of a finished printout](printout)

## Edit the report in a text editor {#edit howto report}
Choose {Plik → Otwórz w edytorze tekstu} (Ctrl+E). The program saves the report as an `.odt` file and opens it in your default editor, where you add the data of your office, comments and signatures.

## Put calculations into the report {#calc howto report results}
In the calculation window set the view you want and choose {Plik → Dodaj do raportu}. Every call adds one picture with its table and description. The calculation has to be saved in the project first.

## What the report says {#content concept report}
- **Code loads** – the data, the formulas with the values put in, the tables of results with the clauses of the code, and the pictures of the model.
- **Own loads** – each item with its calculation, its source and the total.
- **Calculations** – the chosen view, the largest values, the combinations, and the table of assumptions with the clause or publication each one comes from. What does not follow from a code is marked as an assumption of the author of the program.

All the loads listed by the program are characteristic values, without partial factors γ and combination factors ψ. Design values appear only in the combinations of a calculation.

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

## The view is slow or empty {#engine howto view3d trouble}
The program draws 3D models with the graphics card. When the driver causes trouble, switch off {Rysuj modele 3D kartą graficzną (VTK)} in {Plik → Opcje…}, or use the command `RENDERER BASIC`. The simpler engine shows the same, only slower for large models.

=== console | The console and commands | command line keyboard typing script history
> Everything you can click can also be typed; the console shows which command does what you have just done.

## Type a command {#type howto console}
Just start typing in any window, when no text field has the focus. The line appears in the bottom left corner with a list of matching commands. Tab completes the name, Enter runs it, Esc cancels.

Without arguments a command asks for them one by one. With arguments it runs at once:

```
PROJECTNAME House in Gdynia
FIELD s_L 12
CALCADD BAR 0;0;3 6;0;3
```

Arguments with spaces go in double quotes. ↑ and ↓ bring back earlier commands.

![The console with typed commands](console)

## Learn the commands while working {#learn howto console}
Every action in the windows is written to the console as the command that does the same. Open the whole history with {Widok → Konsola}. `HELP` lists the commands, and `HELP` with a name (or a name followed by `HELP`) explains one of them.

Names of commands are the same in every language of the interface. They are all listed in [Commands](commands).

## How long the entries stay {#stay howto console options}
An entry fades after 10 seconds. `CONSOLE TIME 30` changes the time (0 – the entries stay), `CONSOLE LINES 5` the number of lines.

=== options | Options and keyboard shortcuts | settings language colours color renderer theme preferences configuration
> Language, colours of the maps, the drawing engine and your own keyboard shortcuts.

![The options window](optionsdialog)

## Change the language {#language howto language options}
Choose the language in the menu {Język}. All open windows change at once. Your own names and the contents of the database of materials are not translated.

## Change the colours of the maps {#colours howto colours options results}
Choose {Plik → Opcje…}, or {Widok → Kolory map} in a calculation. There are two sets:

- **From white** – white is zero, shades of red are positive, shades of blue negative. The same shade means the same distance from zero.
- **Rainbow** – from blue for the smallest to red for the largest value.

You can also choose whether the colours and values grow together with the animation.

## Change the keyboard shortcuts {#shortcuts howto shortcuts options}
In {Plik → Opcje…} click {Edytuj skróty klawiaturowe}. The file opens in your text editor; each line joins keys with a command:

```
Ctrl+P, *PRINT
Ctrl+F9, *PROJECTNAME New name
ll, *LABLIST
```

A left side with „+” or a key F1–F12 is a shortcut; anything else is an abbreviation typed in the console. The change works as soon as you save the file, and mistakes are reported in the console. {Przywróć domyślne skróty klawiaturowe} goes back to the original file and keeps yours as `shortcuts.bak`.

The default ones are listed in [Keyboard shortcuts](shortcuts).
