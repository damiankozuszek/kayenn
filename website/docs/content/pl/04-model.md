=== calc-window | Okno obliczeń | mes okno tryby paleta pasek narzędzi układ panele
> Jeden widok modelu z narzędziami dookoła: tryby u góry, narzędzia rysowania, paleta po prawej, wiersz poleceń na dole.

![Okno obliczeń w trybie Model](fem-model)

## Otwieranie obliczeń {#open howto calc}
{Obliczenia} w głównym oknie zaczynają nowe, puste. Obliczenia zapisane w projekcie otwiera się z ich wpisu przyciskiem {Otwórz obliczenia}. Kilka obliczeń może być otwartych jednocześnie.

## Tryby {#modes where calc}
| Tryb | Do czego służy |
| --- | --- |
| {Model} | rysowanie, materiały, przekroje, podpory, przeguby, siatka |
| {Obciążenia} | przypadki obciążeń, obciążenia, kombinacje |
| {Wyniki} | mapy, wykresy, reakcje, odczyty |
| {Zbrojenie}, {Stal}, {Drewno} | wymiarowanie betonu, stali i drewna – widoczne po włączeniu dodatku |

Dodatki włącza się w menu {Dodatki}. Dodatek użyty w obliczeniach pokazuje się sam; ukrycie nie usuwa jego danych.

![Hala w trybie {Model}: pręty, podpory i przeguby](hall-model)

## Paleta {#palette where calc}
Paleta po prawej zawsze dotyczy tego, co jest zaznaczone: przy zaznaczonym pręcie pokazuje własności pręta, bez zaznaczenia – ustawienia trybu. Ctrl+B chowa ją i pokazuje; szerokość zmienia się, przeciągając lewą krawędź.

Przy kilku zaznaczonych elementach zmiana własności dotyczy wszystkich, a pole, które się między nimi różni, jest puste.

![Menu okna obliczeń](fem-menus)

## Zaznaczanie elementów {#select howto calc draw}
Wybierz, co zaznacza kliknięcie: {Elementy}, {Krawędzie}, {Węzły} albo {Ściany brył}. Potem:

- kliknięcie – jeden element; Ctrl+kliknięcie – dokłada albo odejmuje,
- Ctrl i przeciągnięcie wokół elementów – od lewej do prawej bierze tylko te w całości w środku, od prawej do lewej także przecięte,
- {Zaznaczanie → Podobne do zaznaczonych} – wszystkie o tych samych własnościach, rodzaju, długości, kierunku albo warstwie,
- {Zaznaczanie → Grupa} – nazwana grupa utworzona poleceniem {Nowa grupa z zaznaczonych}.

Esc usuwa zaznaczenie.

## Pokazywanie i ukrywanie części {#visible howto calc results}
Pasek obok wiersza poleceń przełącza pręty, płyty, bryły, podpory i obciążenia, prawdziwe przekroje i grubości, lokalne osie i numery oraz przezroczystość brył. {Widoczność…} ukrywa pojedyncze elementy, grupy i warstwy. {Pokaż cały model} przywraca wszystko.

## Zapis obliczeń {#save howto calc files}
{Plik → Dodaj do projektu} wstawia obliczenia do projektu jako wpis; później to samo miejsce zapisuje zmiany. Wyniki są przechowywane na tym komputerze, więc zapisane obliczenia otwierają się razem z nimi; na innym komputerze kliknij {Oblicz}.

=== drawing | Rysowanie modelu | rysuj linia słup ściana płyta współrzędne przyciąganie siatka osie kopiuj lustro obrót odsuń wyciągnij utnij płaszczyzna robocza
> Pręty, słupy, płyty i ściany rysowane wprost w widoku 3D, z wpisywaniem wymiarów, przyciąganiem i osiami budynku.

## Rysowanie w oknie {#draw way draw}
Wybierz narzędzie z menu {Rysowanie} i klikaj punkty na widoku; Esc kończy. To sposób dla modeli tworzonych od początku w programie.

| Narzędzie | Jak |
| --- | --- |
| {Pręt} | punkt po punkcie, łańcuch prętów |
| {Słup} | jedno kliknięcie, wysokość ustawiona w palecie |
| {Płyta}, {Płyta prostokątna} | narożniki; dla prostokąta dwa |
| {Ściana} | linia podstawy i wysokość |
| {Okładzina} | powierzchnia, która tylko przekazuje obciążenie na pręty – [Okładziny](claddings) |
| {Otwór} | wycina otwór w płycie pod spodem |
| {Linia}, {Punkt} | geometria bez funkcji, do dzielenia i wyciągania |
| {Woda}, {Zbrojenie gruntu} | do [stateczności zboczy](slope) |

![Osie i kondygnacje jako pomoc](draw-axes) ![Słupy, belki i strop](draw-model)

## Wpisywanie dokładnych wymiarów {#typing howto draw}
Wskaż kursorem kierunek, wpisz wymiar i naciśnij Enter:

| Wpisujesz | Znaczenie |
| --- | --- |
| `4,5` | 4,5 m w kierunku kursora |
| `3;4` albo `0;0;3` | przesunięcie od ostatniego punktu |
| `5<30` | 5 m pod kątem 30° |
| `#1;2;3` | współrzędne w układzie globalnym |

## Płaszczyzna robocza {#plane howto draw}
Punkty klikane w pustym miejscu leżą na płaszczyźnie roboczej: poziomej, jednej z pionowych albo na płaszczyźnie zaznaczonej płyty ({Rysowanie → Płaszczyzna robocza}). Jej poziom ustawia się w palecie.

## Przyciąganie i osie {#snap howto draw}
Kursor łapie punkty, środki, przecięcia i linie modelu. Kropkowane linie pokazują, że jest w jednej linii z innym punktem albo na przedłużeniu linii. Jest też siatka o dowolnym kroku.

Pracę ułatwiają osie budynku: wpisz odstępy, na przykład `3x6 5,4` daje trzy pola po 6 m i jedno 5,4 m. Osie X mają numery, osie Y litery, a Z to kondygnacje.

## Zmiany narysowanego modelu {#edit howto draw}
Zaznacz elementy i wybierz z menu {Edycja}: {Przesuń}, {Kopiuj} (kilka kopii w równych odstępach), {Obróć}, {Lustro}, {Odsuń}, {Wyciągnij} (punkt w słup, krawędź w ścianę), {Utnij}, {Wydłuż}, {Podziel}. Kopie zachowują własności, podpory i obciążenia.

Zaznaczony punkt można przeciągnąć; wszystko, co się w nim kończy, idzie za nim. {Edycja → Cofnij} cofa każdą zmianę.

![Kopiowanie zaznaczonych elementów](draw-copy)

## Rysowanie poleceniami {#commands way draw console}
Każde narzędzie ma polecenie, więc model można wpisać albo wkleić wiersz po wierszu: `CALCADD BAR 0;0;0 0;0;3`, `CALCADD PLATE 0;0;3 6;0;3 6;4;3 0;4;3`. Przydaje się przy regularnych konstrukcjach. Zobacz [Polecenia](commands).

=== import | Import z AutoCADa | dxf dwg autocad rysunek warstwy wczytywanie 3dsolid
> Linie, polilinie, powierzchnie i bryły z rysunku DXF albo DWG stają się elementami modelu.

## Wczytanie rysunku {#load way draw import}
Wybierz {Plik → Wczytaj rysunek…}, wskaż plik i sprawdź jednostkę rysunku. To sposób, gdy geometria już istnieje w AutoCADzie. Kolejny rysunek dodaje się do modelu, a nie zastępuje pierwszego.

DXF jest czytany wprost. DWG wymaga AutoCADa albo bezpłatnego ODA File Converter na komputerze.

![Wczytany rysunek przed wybraniem funkcji linii](import)

## Co staje się czym {#kinds ref import}
| Na rysunku | W modelu |
| --- | --- |
| linie, polilinie, łuki | pręty albo geometria bez funkcji |
| zamknięte polilinie, 3D face, regiony | płyty, otwory, okładziny |
| 3DSOLID, zamknięte siatki | bryły |
| punkty | punkty |

Program proponuje funkcję na podstawie nazw warstw, na przykład słupy, stropy, otwory. Zmienisz ją w palecie; warstwy zostają do zaznaczania.

## Po zmianie rysunku {#reload howto import}
{Plik → Wczytaj ponownie} czyta ten sam plik jeszcze raz. Elementy bez zmian zachowują własności, podpory i obciążenia. Element zmieniony w programie nie podąża już za rysunkiem.

=== elements | Pręty, płyty i bryły | pręt belka słup kolumna płyta powłoka strop ściana tarcza bryła żebro mimośród rodzaje elementów
> Trzy rodzaje elementów można łączyć w jednym modelu; każdy to inny sposób opisania części konstrukcji.

## Jak można zamodelować część konstrukcji {#kinds concept bar plate solid general}
| Element | Do czego | Wyniki |
| --- | --- | --- |
| {Pręt} | belki, słupy, ściągi, cięgna, zbrojenie, pale | N, V, M, T, naprężenie |
| {Płyta} | stropy, ściany, blachy, powłoki | momenty, siły w płaszczyźnie, ścinanie |
| {Bryła} | bloki, grunt, masywne fundamenty, detale | naprężenia |

Funkcję narysowanego elementu wybiera się w palecie. Elementy, które się stykają albo przecinają, łączą się w siatce same; nie trzeba ich ręcznie dzielić.

![Płyty i pręty z prawdziwą grubością i przekrojami](slab-3d)

## Pręty {#bars way bar}
Pręt ma materiał, przekrój, obrót wokół osi i mimośrody ey, ez. Stosuj go tam, gdzie długość jest kilka razy większa od przekroju.

![Paleta pręta](fem-bar)

Sposób pracy pręta wybiera się w palecie:

- {pręt} – przenosi wszystko; {przegubowy} – tylko siłę osiową,
- {cięgno} – tylko rozciąganie, {ściskany} – tylko ściskanie,
- można podać nośności, po których pręt się zrywa albo uplastycznia – zobacz [Obliczenia nieliniowe](nonlinear).

## Żebra pod płytą {#ribs howto bar plate}
Narysuj belkę w płaszczyźnie płyty i włącz {Żebro pod płytą}. Program przesunie jej oś pod płytę, więc obie pracują razem jak przekrój teowy – przez sam model.

![Strop na belkach i słupach](slab-beams)

## Płyty {#plates way plate}
Płyta ma materiał i grubość, pracuje na zginanie i w swojej płaszczyźnie. Stosuj ją do stropów, ścian i blach. W palecie wybiera się pracę w płaszczyźnie; pionowy przekrój gruntu używa płaskiego stanu odkształcenia.

![Paleta płyty](fem-plate)

Siły są podawane w osiach lokalnych: pokażesz je przez {Widok → Pokaż} – x czerwona, y zielona, z niebieska.

## Bryły {#solids way solid}
Bryły pochodzą z rysunku AutoCADa albo z płyty lub ściany wyciągniętej w programie. Stosuj je do masywnych części, gruntu i lokalnych detali. Wynikami są naprężenia w osiach globalnych.

![Paleta bryły](fem-solid)

{Automatyczne podparcie brzegów brył} podpiera boki i spód bloku gruntu. Pręt w bryle może być połączony sztywno albo [z poślizgiem](nonlinear#bond). Części, które się tylko stykają, mogą dostać [kontakt](nonlinear#contact) zamiast sklejenia.

=== sections | Materiały i przekroje | materiał przekrój profil stal beton drewno grunt moduł E własny IPE HEB sztywność
> Materiały ze sztywnością, przekroje z tablic i własne, grunty z podstawowych parametrów.

## Wybór materiału {#material howto material}
Zaznacz elementy i wybierz w palecie rodzinę i materiał: beton, stal, drewno, mur, grunty i inne. Program bierze z niego moduł E, współczynnik Poissona ν i ciężar γ, a do wymiarowania także wytrzymałość.

Dla własnego materiału wybierz {Własny} i wpisz wartości. {Zapisz w bazie} zachowuje go dla innych obliczeń.

## Wybór przekroju {#section howto section bar}
Profile stalowe pochodzą z wbudowanych tablic (dwuteowniki, ceowniki, kątowniki, rury, profile gięte na zimno). Inne kształty podaje się wymiarami: prostokąt, koło, rura, dwuteownik, teownik, kątownik, ceownik, zetownik. {Własny} przyjmuje wprost pole i momenty bezwładności; taki przekrój nie ma naprężeń na krawędziach, nie da się go wymiarować ani uplastycznić.

![Przekroje hali; kolor mówi, który to profil](sections-3d)

![Paleta pręta z materiałem i przekrojem](section-panel) ![Paleta gruntu](soil-panel)

## Grunty {#soil howto material solid slope}
Wybierz rodzaj gruntu i stopień zagęszczenia ID albo plastyczności IL. Sztywność wynika z PN-81/B-03020, a zamiast niej można wpisać wartości z badań. φ, c i kąt dylatancji ψ są potrzebne do uplastycznienia i stateczności zboczy; o wartościach wziętych ze starej normy program ostrzega.

{Poniżej wody gruntowej (γ′ = γ − 10)} nadaje gruntowi ciężar pod wodą.

## Ciężar własny {#weight way own loads}
Ciężar konstrukcji wynika z przekrojów, grubości i ciężarów materiałów. Jest włączony w jednym przypadku obciążeń i ma mnożnik 1,0; współczynnik częściowy pochodzi z kombinacji.

=== supports | Podpory | podparcie utwierdzenie przegub przesuwna sprężysta sprężyna podłoże fundament odrywanie winkler
> Punkty, krawędzie i powierzchnie można zablokować albo oprzeć na sprężynach w każdym z sześciu kierunków.

![Wybór podpory](fem-support)

## Podparcie miejsca {#place way support}
Weź narzędzie {Podpora}, wybierz rodzaj i klikaj punkty, krawędzie albo ściany. Możesz też najpierw zaznaczyć elementy i użyć przycisków w palecie: na obu końcach, na całej długości, na całej powierzchni.

Gotowe rodzaje to {Przegubowa} (bez przesuwu), {Utwierdzenie} (bez przesuwu i obrotu) i {Przesuwna} (tylko pion). Własne dodasz do listy.

## Podpory sprężyste {#springs way support}
Zamiast blokady podaj sztywność: kN/m w punkcie, kN/m² wzdłuż krawędzi, kN/m³ na powierzchni. Podpora powierzchni ze sztywnością pionową to podłoże płyty na gruncie (Winkler). Działa także na odrywanie; dla fundamentu, który się odrywa, użyj [kontaktu z gruntem](nonlinear#contact).

## Jeden rodzaj w wielu miejscach {#types concept support}
Rodzaj podpory z listy modelu jest wspólny: zmień raz jego sztywność, a zmienią się wszystkie miejsca, w których jest użyty.

## Konstrukcja odjeżdża {#mechanism howto support trouble}
Gdy jakaś część może się swobodnie ruszać, obliczenia zatrzymują się z komunikatem o mechanizmie. Sprawdź, czy każda część jest zablokowana w trzech kierunkach i na obrót, czy pręty z przegubami na obu końcach nie mogą się kręcić i czy części, które miały być połączone, naprawdę się stykają.

=== hinges | Przeguby | przegub połączenie podatne węzeł oparcie belka na belce krzyżowanie
> Połączenia prętów i płyt, które obracają się swobodnie, sprężyście albo przenoszą tylko siły.

![Wybór przegubu](fem-hinge)

Bez przegubu wszystkie pręty schodzące się w punkcie są połączone sztywno.

## Przegub w węźle {#place howto hinge bar}
Weź narzędzie {Przegub}, kliknij pręt, a potem jego węzeł. Dla wielu naraz przytrzymaj Ctrl i przeciągnij wokół węzłów.

| Rodzaj | Co zwalnia |
| --- | --- |
| {Przegub} | oba momenty zginające |
| {Przegub tylko wokół osi y}, {Przegub tylko wokół osi z} | jeden z nich |
| {Oparcie belki na belce} | przenosi tylko siły: belka leżąca na drugiej |

## Połączenia podatne {#springs howto hinge}
Zamiast swobodnego obrotu podaj sztywność obrotową w kNm/rad. Własne rodzaje są na liście modelu, tak jak podpory; zmiana dotyczy wszystkich miejsc, w których rodzaj jest użyty.

## Belka leżąca na innej belce {#crossing howto hinge bar}
Dwie krzyżujące się belki są w tym miejscu połączone sztywno. Gdy jedna leży na drugiej, wybierz tam {Oparcie belki na belce}: górna belka biegnie bez przerwy, a między nimi przechodzi tylko siła. W obliczeniach liniowych takie połączenie trzyma też na odrywanie.

![Krokwie oparte na dźwigarach](roof-3d)

## Przeguby płyt {#plates howto hinge plate}
Krawędź płyty może dostać przegub, który pozwala jej obracać się wokół krawędzi, na przykład strop oparty na ścianie.

=== claddings | Okładziny | poszycie pokrycie dachu blacha zbieranie obciążeń powierzchnia rozdział na belki jednokierunkowe dwukierunkowe
> Powierzchnie bez sztywności, które zbierają obciążenie z obszaru i przekazują je na pręty.

## Kiedy użyć okładziny {#use way cladding loads snow wind}
Narysuj okładzinę na szkielecie prętowym, gdy obciążenie jest w kN/m², a płyty nie ma: blacha, szkło, membrana. Nie ma materiału ani ciężaru i nie wchodzi do siatki. Śnieg i wiatr z projektu albo z symulacji można ułożyć wprost na niej.

## Tworzenie okładzin {#make howto cladding}
Narysuj je przez {Rysowanie → Okładzina} albo pozwól programowi znaleźć dach i ściany szkieletu przyciskami automatycznymi w palecie. Otwory wycina {Otwór}.

![Okładziny dachu i ścian hali; strzałki pokazują kierunek przekazywania](claddings)

## Jak dzieli się obciążenie {#ways concept cladding}
- **Dwukierunkowo** – każde miejsce oddaje obciążenie najbliższemu prętowi, więc pole kwadratowe daje trójkąty i trapezy.
- **Jednokierunkowo** – obciążenie idzie wzdłuż wybranego kierunku na pręty po obu stronach, jak w blasze fałdowej.

Strzałki na okładzinie pokazują kierunek. Można też wskazać, które pręty przejmują obciążenie. {Widok → Pokaż} potrafi pokazać obciążenia, które pręty naprawdę dostają. Obciążona okładzina, która nie leży na żadnym pręcie, jest zgłaszana jako błąd.

![Paleta okładziny](cladding-panel)

![Obciążenie, które pręty dostają od okładzin](cladding-loads)

=== mesh | Siatka elementów skończonych | siatka rozmiar zagęszczenie gęstość element czworokąt trójkąt czworościan
> Program robi siatkę sam; Ty decydujesz, jak jest gęsta i gdzie ma być gęstsza.

## Ustawienie rozmiaru {#size howto mesh}
Bez zaznaczenia paleta trybu {Model} zawiera rozmiar elementów. Płyty mogą mieć własny. Kliknij {Siatka}, żeby obejrzeć siatkę przed obliczeniami; i tak powstanie po kliknięciu {Oblicz}.

Dla stropów dobrym początkiem jest od jednej do dwóch grubości płyty i co najmniej 6–8 elementów na przęsło.

## Zagęszczenie w jednym miejscu {#refine howto mesh}
Weź narzędzie {Zagęszczenie} i kliknij punkt, krawędź albo powierzchnię. Wybierz, ile razy mniejsze mają być elementy i jak daleko to sięga; dalej rosną stopniowo.

![Siatka zagęszczona przy jednym słupie](mesh)

![Paleta zagęszczenia](mesh-panel)

## Czy siatka jest wystarczająco gęsta? {#check howto mesh results}
Zmniejsz rozmiar o połowę i porównaj potrzebne wyniki. Najpierw ustalają się przemieszczenia, później momenty, a na końcu siły poprzeczne i naprężenia w narożach. Naprężenie w ostrym narożu wklęsłym albo pod siłą punktową rośnie bez granic – takie miejsce nie ma dokładnej wartości; oceniaj je po sile.

Jak powstaje siatka, opisuje strona [Generator siatki](algo-mesh).
