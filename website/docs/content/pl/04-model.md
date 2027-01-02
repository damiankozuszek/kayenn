=== calc-window | Okno obliczeń | mes okno tryby paleta pasek narzędzi układ panele
> Okno obliczeń zawiera model wraz z obciążeniami, wynikami i wymiarowaniem. Strona opisuje tryby pracy, paletę, zaznaczanie i widoczność.

![Okno obliczeń w trybie Model](fem-model)

## Otwieranie obliczeń {#open howto calc}
Menu {Obliczenia} w głównym oknie otwiera nowe, puste obliczenia. Obliczenia zapisane w projekcie otwiera się z ich wpisu przyciskiem {Otwórz obliczenia}. Kilka obliczeń może być otwartych jednocześnie.

## Tryby {#modes where calc}
| Tryb | Do czego służy |
| --- | --- |
| {Model} | rysowanie, materiały, przekroje, podpory, przeguby, siatka |
| {Obciążenia} | przypadki obciążeń, obciążenia, kombinacje |
| {Wyniki} | mapy, wykresy, reakcje, odczyty |
| {Zbrojenie}, {Stal}, {Drewno} | wymiarowanie betonu, stali i drewna – widoczne po włączeniu dodatku |

Dodatki włącza się w menu {Dodatki}. Dodatek użyty w obliczeniach jest widoczny automatycznie; ukrycie nie usuwa jego danych.

![Hala w trybie {Model}: pręty, podpory i przeguby](hall-model)

## Paleta {#palette where calc}
Paleta po prawej zawsze dotyczy tego, co jest zaznaczone: przy zaznaczonym pręcie pokazuje własności pręta, bez zaznaczenia – ustawienia trybu. Ctrl+B ukrywa ją i pokazuje; szerokość zmienia się przez przeciągnięcie lewej krawędzi.

Przy kilku zaznaczonych elementach zmiana własności dotyczy wszystkich, a pole, które się między nimi różni, jest puste.

![Menu okna obliczeń](fem-menus)

## Zaznaczanie elementów {#select howto calc draw}
Kliknięcie może zaznaczać: {Elementy}, {Krawędzie}, {Węzły} albo {Ściany brył}. Sposoby zaznaczania:

- kliknięcie – jeden element; Ctrl+kliknięcie – dokłada albo odejmuje,
- Ctrl i przeciągnięcie wokół elementów – od lewej do prawej bierze tylko te w całości w środku, od prawej do lewej także przecięte,
- {Zaznaczanie → Podobne do zaznaczonych} – wszystkie o tych samych własnościach, rodzaju, długości, kierunku albo warstwie,
- {Zaznaczanie → Grupa} – nazwana grupa utworzona poleceniem {Nowa grupa z zaznaczonych}.

Esc usuwa zaznaczenie.

## Pokazywanie i ukrywanie części {#visible howto calc results}
Pasek obok wiersza poleceń przełącza pręty, płyty, bryły, podpory i obciążenia, rzeczywiste przekroje i grubości, lokalne osie i numery oraz przezroczystość brył. {Widoczność…} ukrywa pojedyncze elementy, grupy i warstwy. {Pokaż cały model} przywraca wszystko.

## Zapis obliczeń {#save howto calc files}
{Plik → Dodaj do projektu} wstawia obliczenia do projektu jako wpis; później to samo miejsce zapisuje zmiany. Wyniki są przechowywane na tym komputerze, więc zapisane obliczenia otwierają się razem z nimi; na innym komputerze kliknąć {Oblicz}.

## Przebieg obliczeń {#workflow howto calc}
^ Od pustego okna do wymiarowania
| Krok | Tryb | Czynność |
| --- | --- | --- |
| 1 | {Model} | geometria: rysowanie lub import |
| 2 | {Model} | materiały, przekroje, grubości |
| 3 | {Model} | podpory, przeguby, rozmiar siatki |
| 4 | {Obciążenia} | przypadki obciążeń i ich rodzaje, w jednym z nich ciężar własny |
| 5 | {Obciążenia} | obciążenia, kombinacje |
| 6 | {Wyniki} | wybór analizy, {Oblicz}, [kontrola](analyses#verify) |
| 7 | {Zbrojenie}, {Stal}, {Drewno} | wymiarowanie zaznaczonych elementów |

Po zmianie modelu wyniki tracą ważność i obliczenia trzeba powtórzyć.

=== drawing | Rysowanie modelu | rysuj linia słup ściana płyta współrzędne przyciąganie siatka osie kopiuj lustro obrót odsuń wyciągnij utnij płaszczyzna robocza
> Pręty, słupy, płyty i ściany rysowane wprost w widoku 3D, z wpisywaniem wymiarów, przyciąganiem i osiami budynku.

## Rysowanie w oknie {#draw way draw}
Należy wybrać narzędzie z menu {Rysowanie} i klikać punkty na widoku; Esc kończy. Sposób ten jest właściwy dla modeli tworzonych od początku w programie.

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
Należy wskazać kursorem kierunek, wpisać wymiar i nacisnąć Enter:

| Wpisujesz | Znaczenie |
| --- | --- |
| `4,5` | 4,5 m w kierunku kursora |
| `3;4` albo `0;0;3` | przesunięcie od ostatniego punktu |
| `5<30` | 5 m pod kątem 30° |
| `#1;2;3` | współrzędne w układzie globalnym |

## Płaszczyzna robocza {#plane howto draw}
Punkty klikane w pustym miejscu leżą na płaszczyźnie roboczej: poziomej, jednej z pionowych albo na płaszczyźnie zaznaczonej płyty ({Rysowanie → Płaszczyzna robocza}). Jej poziom ustawia się w palecie.

## Przyciąganie i osie {#snap howto draw}
Kursor jest przyciągany do punktów, środków, przecięć i linii modelu. Linie kropkowane wskazują położenie w jednej linii z innym punktem albo na przedłużeniu linii. Dostępna jest także siatka o dowolnym kroku.

Osie budynku określa się odstępami; na przykład `3x6 5,4` daje trzy pola po 6 m i jedno 5,4 m. Osie X mają numery, osie Y litery, a Z to kondygnacje.

## Zmiany narysowanego modelu {#edit howto draw}
Należy zaznaczyć elementy i wybrać z menu {Edycja}: {Przesuń}, {Kopiuj} (kilka kopii w równych odstępach), {Obróć}, {Lustro}, {Odsuń}, {Wyciągnij} (punkt w słup, krawędź w ścianę), {Utnij}, {Wydłuż}, {Podziel}. Kopie zachowują własności, podpory i obciążenia.

Zaznaczony punkt można przeciągnąć; elementy, które się w nim kończą, przesuwają się razem z nim. {Edycja → Cofnij} cofa każdą zmianę.

![Kopiowanie zaznaczonych elementów](draw-copy)

## Rysowanie poleceniami {#commands way draw console}
Każde narzędzie ma polecenie, więc model można wpisać albo wkleić wiersz po wierszu: `CALCADD BAR 0;0;0 0;0;3`, `CALCADD PLATE 0;0;3 6;0;3 6;4;3 0;4;3`. Sposób ten jest wygodny przy regularnych konstrukcjach. Zobacz [Polecenia](commands).

## Zasady idealizacji {#advice concept draw elements}
- Płyty rysuje się w ich powierzchni środkowej, a pręty w osiach. Różnice poziomów wprowadza się mimośrodami, a nie krótkimi dodatkowymi prętami.
- Osie ścian i słupów powinny schodzić się z płytą w jednym punkcie. Przesunięcia o kilka centymetrów, bez znaczenia dla pracy konstrukcji, tworzą bardzo małe elementy i lepiej je usunąć.
- Małe otwory, mniejsze mniej więcej od grubości płyty, zwykle można pominąć w modelu globalnym.
- Części rozdzielone dylatacją wymagają osobnych elementów z odstępem, a nie wspólnej krawędzi.
- Symetrię można wykorzystać do zmniejszenia modelu tylko wtedy, gdy symetryczne są również obciążenia.

Elementy, które mają współpracować, muszą mieć wspólny punkt, krawędź lub powierzchnię. Pokazuje to siatka: w elementach połączonych węzły się pokrywają.

=== import | Import z AutoCADa | dxf dwg autocad rysunek warstwy wczytywanie 3dsolid
> Linie, polilinie, powierzchnie i bryły z rysunku DXF albo DWG stają się elementami modelu.

## Wczytanie rysunku {#load way draw import}
Należy wybrać {Plik → Wczytaj rysunek…}, wskazać plik i sprawdzić jednostkę rysunku. Sposób ten jest właściwy, gdy geometria została już przygotowana w AutoCADzie. Kolejny rysunek dodaje się do modelu, a nie zastępuje pierwszego.

DXF jest czytany wprost. DWG wymaga AutoCADa albo bezpłatnego ODA File Converter na komputerze.

![Wczytany rysunek przed wybraniem funkcji linii](import)

## Przypisanie funkcji elementom {#kinds ref import}
| Na rysunku | W modelu |
| --- | --- |
| linie, polilinie, łuki | pręty albo geometria bez funkcji |
| zamknięte polilinie, 3D face, regiony | płyty, otwory, okładziny |
| 3DSOLID, zamknięte siatki | bryły |
| punkty | punkty |

Program proponuje funkcję na podstawie nazw warstw, na przykład słupy, stropy, otwory. Można ją zmienić w palecie; warstwy nadal służą do zaznaczania.

## Po zmianie rysunku {#reload howto import}
{Plik → Wczytaj ponownie} czyta ten sam plik jeszcze raz. Elementy bez zmian zachowują własności, podpory i obciążenia. Element zmieniony w programie nie podąża już za rysunkiem.

## Przygotowanie rysunku {#prepare howto import}
^ Zalecany stan rysunku przed wczytaniem
| Zagadnienie | Zalecenie |
| --- | --- |
| warstwy | osobne dla słupów, belek, stropów, ścian i otworów |
| linie | tylko osie konstrukcji, bez kreskowania, wymiarów i opisów |
| stropy | zamknięte polilinie |
| otwory | zamknięte polilinie na własnej warstwie lub wewnątrz obrysu stropu |
| końce linii | schodzące się dokładnie; tolerancję łączenia można ustawić |
| bryły | ściany płaskie lub walcowe |
| początek układu | w pobliżu konstrukcji; bardzo duże współrzędne zmniejszają dokładność |

Jednostkę rysunku należy od razu skontrolować, mierząc znany wymiar narzędziem {Pomiar odległości}.

=== elements | Pręty, płyty i bryły | pręt belka słup kolumna płyta powłoka strop ściana tarcza bryła żebro mimośród rodzaje elementów
> Konstrukcję modeluje się prętami, płytami i bryłami, które można łączyć w jednym modelu. Strona podaje ich własności i kryteria wyboru.

## Sposoby modelowania części konstrukcji {#kinds concept bar plate solid general}
| Element | Do czego | Wyniki |
| --- | --- | --- |
| {Pręt} | belki, słupy, ściągi, cięgna, zbrojenie, pale | N, V, M, T, naprężenie |
| {Płyta} | stropy, ściany, blachy, powłoki | momenty, siły w płaszczyźnie, ścinanie |
| {Bryła} | bloki, grunt, masywne fundamenty, detale | naprężenia |

Funkcję narysowanego elementu wybiera się w palecie. Elementy, które się stykają albo przecinają, łączą się w siatce automatycznie, bez ręcznego dzielenia.

![Płyty i pręty z rzeczywistą grubością i przekrojami](slab-3d)

## Pręty {#bars way bar}
Pręt ma materiał, przekrój, obrót wokół osi i mimośrody ey, ez. Stosuje się go, gdy długość jest kilka razy większa od przekroju.

![Paleta pręta](fem-bar)

Sposób pracy pręta wybiera się w palecie:

- {pręt} – przenosi wszystkie siły wewnętrzne; {przegubowy} – tylko siłę osiową,
- {cięgno} – tylko rozciąganie, {ściskany} – tylko ściskanie,
- można podać nośności, po których pręt się zrywa albo uplastycznia – zobacz [Obliczenia nieliniowe](nonlinear).

## Żebra pod płytą {#ribs howto bar plate}
Należy narysować belkę w płaszczyźnie płyty i włączyć {Żebro pod płytą}. Program przesunie jej oś pod płytę, dzięki czemu oba elementy współpracują jak przekrój teowy.

![Strop na belkach i słupach](slab-beams)

## Płyty {#plates way plate}
Płyta ma materiał i grubość, pracuje na zginanie i w swojej płaszczyźnie. Stosuje się ją do stropów, ścian i blach. W palecie wybiera się pracę w płaszczyźnie; pionowy przekrój gruntu używa płaskiego stanu odkształcenia.

![Paleta płyty](fem-plate)

Siły są podawane w osiach lokalnych: ich wyświetlanie włącza {Widok → Pokaż}: x czerwona, y zielona, z niebieska.

## Bryły {#solids way solid}
Bryły pochodzą z rysunku AutoCADa albo z płyty lub ściany wyciągniętej w programie. Stosuje się je do masywnych części, gruntu i lokalnych detali. Wynikami są naprężenia w osiach globalnych.

![Paleta bryły](fem-solid)

{Automatyczne podparcie brzegów brył} podpiera boki i spód bloku gruntu. Pręt w bryle może być połączony sztywno albo [z poślizgiem](nonlinear#bond). Części, które się tylko stykają, mogą mieć [kontakt](nonlinear#contact) zamiast sklejenia.

## Kryteria wyboru elementu {#choice concept bar plate solid general}
Wybór zależy od proporcji danej części i od potrzebnych wyników.

^ Przybliżone granice stosowania
| Część | Proporcje | Element |
| --- | --- | --- |
| belka, słup | długość co najmniej 3 razy większa od wysokości | pręt |
| belka-ściana, ściana | długość mniejsza niż 3 wysokości | płyta |
| strop, powłoka | grubość nie większa niż 1/5 rozpiętości | płyta |
| blok, fundament, szczegół węzła | wymiary tego samego rzędu | bryła |

W pręcie zakłada się, że przekroje płaskie pozostają płaskie, a w płycie – że normalna do powierzchni środkowej pozostaje prosta. Oba założenia zawodzą przy podporach, siłach skupionych i nagłych zmianach przekroju, na odcinku o długości zbliżonej do wysokości. Bryły nie mają tego ograniczenia, wymagają jednak znacznie większej liczby niewiadomych i nie dają bezpośrednio sił wewnętrznych, co utrudnia wymiarowanie według norm.

Pręty, płyty i bryły różnią się stopniami swobody: bryła nie ma obrotów. Pręt kończący się na bryle w jednym węźle tworzy więc przegub; aby go utwierdzić, należy wprowadzić go w głąb bryły. Sformułowanie elementów opisuje strona [Elementy skończone](algo-elements).

=== sections | Materiały i przekroje | materiał przekrój profil stal beton drewno grunt moduł E własny IPE HEB sztywność
> Materiały ze sztywnością, przekroje z tablic i własne, grunty z podstawowych parametrów.

## Wybór materiału {#material howto material}
Należy zaznaczyć elementy i wybrać w palecie rodzinę i materiał: beton, stal, drewno, mur, grunty i inne. Materiał określa moduł E, współczynnik Poissona ν i ciężar γ, a do wymiarowania także wytrzymałość.

Dla własnego materiału należy wybrać {Własny} i wpisać wartości. {Zapisz w bazie} zachowuje go dla innych obliczeń.

## Wybór przekroju {#section howto section bar}
Profile stalowe pochodzą z wbudowanych tablic (dwuteowniki, ceowniki, kątowniki, rury, profile gięte na zimno). Inne kształty podaje się wymiarami: prostokąt, koło, rura, dwuteownik, teownik, kątownik, ceownik, zetownik. {Własny} przyjmuje wprost pole i momenty bezwładności; taki przekrój nie ma naprężeń na krawędziach, nie można go wymiarować ani uplastycznić.

![Przekroje hali; kolor mówi, który to profil](sections-3d)

![Paleta pręta z materiałem i przekrojem](section-panel) ![Paleta gruntu](soil-panel)

## Grunty {#soil howto material solid slope}
Należy wybrać rodzaj gruntu i stopień zagęszczenia ID albo plastyczności IL. Sztywność wynika z PN-81/B-03020, a zamiast niej można wpisać wartości z badań. φ, c i kąt dylatancji ψ są potrzebne do uplastycznienia i stateczności zboczy; o wartościach wziętych ze starej normy program ostrzega.

{Poniżej wody gruntowej (γ′ = γ − 10)} nadaje gruntowi ciężar pod wodą.

## Ciężar własny {#weight way own loads}
Ciężar konstrukcji wynika z przekrojów, grubości i ciężarów materiałów. Jest włączony w jednym przypadku obciążeń i ma mnożnik 1,0; współczynnik częściowy pochodzi z kombinacji.

## Typowe wartości stałych sprężystości {#values ref material}
^ Wartości do wstępnej kontroli danych
| Materiał | E [GPa] | ν | γ [kN/m³] |
| --- | --- | --- | --- |
| beton C30/37, doraźnie | 33 | 0,2 | 25 |
| stal konstrukcyjna | 210 | 0,3 | 78,5 |
| drewno C24, wzdłuż włókien | 11 | – | 4–5 |

Beton przyjmuje się jako niezarysowany, z modułem doraźnym. Sztywność długotrwałą i po zarysowaniu uwzględnia się przy obliczaniu ugięcia w [wymiarowaniu płyt](rc-plates#deflection). W konstrukcji statycznie niewyznaczalnej rozkład sił zależy tylko od stosunku sztywności, a przemieszczenia – od jej wartości bezwzględnej.

=== supports | Podpory | podparcie utwierdzenie przegub przesuwna sprężysta sprężyna podłoże fundament odrywanie winkler
> Przemieszczenia i obroty punktów, krawędzi i powierzchni można zablokować lub ograniczyć sprężyście w każdym z sześciu kierunków.

![Wybór podpory](fem-support)

## Nadawanie podpór {#place way support}
Po wybraniu narzędzia {Podpora} i rodzaju podpory wskazuje się punkty, krawędzie albo ściany. Można też najpierw zaznaczyć elementy i użyć przycisków w palecie: na obu końcach, na całej długości, na całej powierzchni.

Gotowe rodzaje to {Przegubowa} (bez przesuwu), {Utwierdzenie} (bez przesuwu i obrotu) i {Przesuwna} (tylko pion). Listę można uzupełnić własnymi rodzajami.

## Podpory sprężyste {#springs way support}
Zamiast blokady można podać sztywność: kN/m w punkcie, kN/m² wzdłuż krawędzi, kN/m³ na powierzchni. Podpora powierzchni ze sztywnością pionową to podłoże płyty na gruncie (Winkler). Działa także na odrywanie; dla fundamentu, który się odrywa, użyć [kontaktu z gruntem](nonlinear#contact).

## Wspólne rodzaje podpór {#types concept support}
Rodzaj podpory z listy modelu jest wspólny: zmiana jego sztywności dotyczy wszystkich miejsc, w których został użyty.

## Mechanizm – konstrukcja geometrycznie zmienna {#mechanism howto support trouble}
Jeżeli część konstrukcji może się przemieszczać bez oporu, obliczenia zostają przerwane z komunikatem o mechanizmie. Należy wtedy sprawdzić, czy każda część jest podparta w trzech kierunkach i zabezpieczona przed obrotem, czy pręty z przegubami na obu końcach nie mogą się obracać wokół własnej osi oraz czy części, które mają być połączone, rzeczywiście się stykają.

## Oszacowanie współczynnika podatności podłoża {#winkler concept support}
Model Winklera zakłada, że nacisk w punkcie jest proporcjonalny do osiadania w tym samym punkcie, $p = k s$. Współczynnik $k$ nie jest cechą samego gruntu; zależy także od wymiarów fundamentu. Jego rząd wielkości wynika z osiadania półprzestrzeni sprężystej:
$$k \approx \frac{E_0}{\omega B (1 - \nu^2)}$$ {winkler}
gdzie $B$ jest szerokością fundamentu, a $\omega$ współczynnikiem kształtu bliskim 1.

*Przykład.* Dla $E_0$ = 50 MPa, $\nu$ = 0,3, $B$ = 10 m i $\omega$ = 1 ze wzoru (@winkler) otrzymuje się $k$ = 5500 kN/m³.

Model nie odtwarza wzajemnego wpływu sąsiednich obszarów: płyta obciążona równomiernie osiada równomiernie i bez zginania. Jeżeli ma to znaczenie, grunt należy zamodelować [bryłami](elements#solids). Wrażliwość wyników najlepiej ocenić, powtarzając obliczenia dla $k$ dwukrotnie mniejszego i dwukrotnie większego.

## Wpływ podpór na wyniki {#influence concept support results}
Podpory są często najmniej pewną częścią modelu. Sztywna podpora przyciąga siły; ściana lub słup zamodelowane z rzeczywistą sztywnością dają w płycie mniejsze momenty niż krawędź utwierdzona, a większe niż przegubowa. Podpory punktowe płyt wywołują teoretycznie nieskończony moment, który przy [wymiarowaniu](algo-rc#forces) podlega uśrednieniu.

=== hinges | Przeguby | przegub połączenie podatne węzeł oparcie belka na belce krzyżowanie
> Połączenia prętów i płyt, które obracają się swobodnie, sprężyście albo przenoszą tylko siły.

![Wybór przegubu](fem-hinge)

Bez przegubu wszystkie pręty schodzące się w punkcie są połączone sztywno.

## Przegub w węźle {#place howto hinge bar}
Po wybraniu narzędzia {Przegub} wskazuje się pręt, a następnie jego węzeł. Wiele przegubów jednocześnie nadaje się, przeciągając z klawiszem Ctrl wokół węzłów.

| Rodzaj | Co zwalnia |
| --- | --- |
| {Przegub} | oba momenty zginające |
| {Przegub tylko wokół osi y}, {Przegub tylko wokół osi z} | jeden z nich |
| {Oparcie belki na belce} | przenosi tylko siły: belka leżąca na drugiej |

## Połączenia podatne {#springs howto hinge}
Zamiast swobodnego obrotu można podać sztywność obrotową w kNm/rad. Własne rodzaje są na liście modelu, tak jak podpory; zmiana dotyczy wszystkich miejsc, w których rodzaj jest użyty.

## Belka leżąca na innej belce {#crossing howto hinge bar}
Dwie krzyżujące się belki są w tym miejscu połączone sztywno. Gdy jedna leży na drugiej, należy wybrać tam {Oparcie belki na belce}: górna belka biegnie bez przerwy, a między nimi przechodzi tylko siła. W obliczeniach liniowych takie połączenie trzyma też na odrywanie.

![Krokwie oparte na dźwigarach](roof-3d)

## Przeguby płyt {#plates howto hinge plate}
Krawędź płyty może mieć przegub umożliwiający obrót wokół tej krawędzi, na przykład strop oparty na ścianie.

## Kiedy węzeł jest sztywny, a kiedy przegubowy {#classes concept hinge steel}
Dla węzłów stalowych PN-EN 1993-1-8, 5.2.2.5, klasyfikuje początkową sztywność obrotową $S_{j,ini}$ w odniesieniu do sztywności łączonej belki.

^ Klasyfikacja węzłów belki ze słupem ze względu na sztywność
| Klasa | Warunek |
| --- | --- |
| nominalnie przegubowy | $S_{j,ini} \le 0,5 E I_b / L_b$ |
| sztywny, ramy stężone | $S_{j,ini} \ge 8 E I_b / L_b$ |
| sztywny, pozostałe ramy | $S_{j,ini} \ge 25 E I_b / L_b$ |
| podatny | między tymi granicami |

*Przykład.* Dla belki IPE 300 o rozpiętości 6 m $E I_b / L_b$ = 2925 kNm/rad. Węzeł można modelować jako przegub do 1460 kNm/rad, a jako sztywny od 23 400 kNm/rad w ramie stężonej. Między tymi wartościami należy podać sztywność.

=== claddings | Okładziny | poszycie pokrycie dachu blacha zbieranie obciążeń powierzchnia rozdział na belki jednokierunkowe dwukierunkowe
> Powierzchnie bez sztywności, które zbierają obciążenie z obszaru i przekazują je na pręty.

## Kiedy użyć okładziny {#use way cladding loads snow wind}
Należy narysować okładzinę na szkielecie prętowym, gdy obciążenie jest w kN/m², a płyty nie ma: blacha, szkło, membrana. Nie ma materiału ani ciężaru i nie wchodzi do siatki. Śnieg i wiatr z projektu albo z symulacji można ułożyć wprost na niej.

## Tworzenie okładzin {#make howto cladding}
Okładziny rysuje się poleceniem {Rysowanie → Okładzina}; dach i ściany szkieletu program może też rozpoznać automatycznie, po użyciu przycisków w palecie. Otwory wycina {Otwór}.

![Okładziny dachu i ścian hali; strzałki pokazują kierunek przekazywania](claddings)

## Rozdział obciążenia {#ways concept cladding}
- **Dwukierunkowo** – obciążenie z każdego miejsca przejmuje najbliższy pręt, więc pole kwadratowe dzieli się na trójkąty i trapezy.
- **Jednokierunkowo** – obciążenie idzie wzdłuż wybranego kierunku na pręty po obu stronach, jak w blasze fałdowej.

Strzałki na okładzinie pokazują kierunek. Można też wskazać, które pręty przejmują obciążenie. {Widok → Pokaż} wyświetla obciążenia rzeczywiście przekazane na pręty. Obciążona okładzina, która nie leży na żadnym pręcie, jest zgłaszana jako błąd.

![Paleta okładziny](cladding-panel)

![Obciążenie, które pręty dostają od okładzin](cladding-loads)

## Przykład {#example concept cladding}
Płatwie o rozstawie 1,5 m i rozpiętości 6 m podpierają okładzinę jednokierunkową obciążoną śniegiem 0,72 kN/m². Płatew pośrednia otrzymuje $0,72 · 1,5 = 1,08$ kN/m, a skrajna połowę tej wartości, 0,54 kN/m. Przy rozdziale dwukierunkowym na polu 1,5 × 6 m płatew otrzymuje z każdej strony obciążenie trapezowe o takiej samej rzędnej 0,54 kN/m, malejące do zera na końcach; pozostała część, z dwóch trójkątów o polu $1,5^2/4$ = 0,56 m² każdy, przechodzi na rygle.

Suma przekazanych obciążeń jest zawsze równa całkowitemu obciążeniu okładziny, co można skontrolować na podstawie sumy reakcji.

=== mesh | Siatka elementów skończonych | siatka rozmiar zagęszczenie gęstość element czworokąt trójkąt czworościan
> Siatka elementów skończonych powstaje automatycznie. Użytkownik ustala jej gęstość, od której zależy dokładność wyników.

## Ustawienie rozmiaru {#size howto mesh}
Bez zaznaczenia paleta trybu {Model} zawiera rozmiar elementów. Płyty mogą mieć własny. Przycisk {Siatka} pozwala obejrzeć siatkę przed obliczeniami; w przeciwnym razie powstaje ona po uruchomieniu {Oblicz}.

Dla stropów zaleca się początkowo rozmiar od jednej do dwóch grubości płyty i co najmniej 6–8 elementów na przęsło.

## Zagęszczenie lokalne {#refine howto mesh}
Narzędziem {Zagęszczenie} wskazuje się punkt, krawędź albo powierzchnię. Podaje się krotność zmniejszenia elementów i zasięg; poza nim rozmiar rośnie stopniowo.

![Siatka zagęszczona przy jednym słupie](mesh)

![Paleta zagęszczenia](mesh-panel)

## Kontrola gęstości siatki {#check howto mesh results}
Kontrola polega na zmniejszeniu rozmiaru o połowę i porównaniu istotnych wyników. Najszybciej ustalają się przemieszczenia, później momenty, a na końcu siły poprzeczne i naprężenia w narożach. Naprężenie w ostrym narożu wklęsłym albo pod siłą punktową rośnie bez granic – taka wartość nie ma znaczenia fizycznego; miejsce to ocenia się na podstawie siły.

Sposób tworzenia siatki opisuje strona [Generator siatki](algo-mesh).

## Oszacowanie błędu dyskretyzacji {#study howto mesh results validation}
Błąd regularnego rozwiązania maleje z rozmiarem elementów $h$ jak $h^p$, gdzie dla przemieszczeń $p \approx 2$. Dwa obliczenia, dla rozmiarów $h$ i $h/2$, pozwalają dokładniej oszacować wartość ścisłą (ekstrapolacja Richardsona):
$$f \approx f_{h/2} + \frac{f_{h/2} - f_h}{2^p - 1}$$ {richardson}
*Przykład.* Ugięcie 10,00 mm dla $h$ = 0,5 m i 10,30 mm dla $h$ = 0,25 m daje $10,30 + 0,30/3 = 10,40$ mm. Błąd gęstszej siatki wynosi zatem około 1 %.

Jeżeli różnice nie maleją wraz z zagęszczaniem, miejsce jest osobliwe, a odczytana w nim wartość nie ma znaczenia fizycznego.

^ Typowe osobliwości
| Miejsce | Wielkość bez skończonej wartości | Zalecany odczyt |
| --- | --- | --- |
| podpora lub siła punktowa na płycie | moment, siła poprzeczna | wartość przy licu słupa, średnia na paśmie |
| naroże wklęsłe, naroże otworu | moment, naprężenie | średnia na szerokości równej grubości |
| koniec ściany pod stropem | moment, siła poprzeczna | jak przy słupie |
| ostra krawędź wklęsła bryły | naprężenie | naprężenie w pewnej odległości od krawędzi lub wyokrąglenie w modelu |
