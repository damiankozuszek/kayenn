=== analyses | Rodzaje analizy | analiza obliczenia uruchomienie statyka wyboczenie drgania własne częstotliwość przerwij
> Co można policzyć dla modelu, jak to uruchomić i co sprawdzić, gdy obliczenia się zatrzymają.

## Wybór analizy i uruchomienie {#run howto analysis}
Wybierz {Analiza → Rodzaj analizy} i kliknij {Oblicz}. Liczona jest tylko wybrana analiza; wyniki pozostałych zostają, dopóki model się nie zmieni.

| Analiza | Na co odpowiada |
| --- | --- |
| {Statyka} | przemieszczenia, siły, naprężenia, reakcje – liniowo albo [nieliniowo](nonlinear) |
| {Wyboczenie} | ile razy może wzrosnąć obciążenie, zanim konstrukcja się wyboczy |
| {Częstotliwość drgań własnych} | częstotliwości i postacie drgań |
| {Etapy budowy} | stan po każdym [etapie budowy](stages) |
| {Przepływ ciepła} | [temperatury](heat-water), ustalone albo w czasie |
| {Filtracja wody w gruncie} | [woda w gruncie](heat-water#seep) |
| {Stateczność zbocza} | [współczynnik stateczności zbocza](slope) |

## Wyboczenie {#buckling way buckling}
Wybierz {Wyboczenie}, żeby dostać mnożnik αcr i postać wyboczenia dla każdego przypadku i kombinacji. αcr = 3,5 oznacza, że obciążenie mogłoby wzrosnąć 3,5 raza, zanim sprężysta konstrukcja straci stateczność. Przy dużym αcr wpływ przechyłu można pominąć; PN-EN 1993-1-1 stawia granicę na 10 dla analizy sprężystej.

![Wyboczenie blachownicy](buckling)

Imperfekcji i uplastycznienia tu nie ma, więc αcr to górna granica, a nie nośność. To samo obliczenie daje długości wyboczeniowe do [wymiarowania stali](steel) i drewna.

![Cztery pierwsze postacie wyboczenia](buckling-shapes)

## Drgania własne {#modal way modal}
Wybierz {Częstotliwość drgań własnych} i liczbę postaci. Masa elementów jest liczona zawsze; masę innych obciążeń dodaje się, wpisując mnożnik przy przypadku, na przykład 0,3 dla użytkowego.

![Pierwsza postać drgań kładki](modal)

Wielkość postaci nic nie mówi o prawdziwych przemieszczeniach; liczą się tylko kształt i częstotliwość.

![Cztery pierwsze postacie drgań](modal-shapes)

## Komunikaty zatrzymujące obliczenia {#errors howto analysis trouble}
- **Mechanizm** – jakaś część może się swobodnie ruszać; zobacz [Podpory](supports#mechanism).
- **Brak ciężaru własnego** – program pyta, czy liczyć dalej, bo ciężaru konstrukcji nie ma w żadnym przypadku.
- **Brak równowagi** – w obliczeniach nieliniowych obciążenie przekracza nośność. Wynik podaje osiągnięty mnożnik.

{Analiza → Przerwij obliczenia} zatrzymuje trwające obliczenia.

## Ile to trwa {#time concept analysis mesh}
Statyka liniowa jest szybka, bo macierz rozkłada się raz dla wszystkich przypadków. Najdroższe są bryły. Obliczenia nieliniowe rozwiązują każdą kombinację osobno, krok po kroku, więc najpierw znajdź właściwy model i ważne kombinacje w obliczeniach liniowych.

=== nonlinear | Obliczenia nieliniowe | nieliniowe plastyczne uplastycznienie cięgno kontakt tarcie rysa zarysowanie poślizg przyczepność duże przemieszczenia zniszczenie nośność graniczna
> Cięgna, uplastycznienie, rysy, kontakt, poślizg i duże przemieszczenia; każde włącza się tylko tam, gdzie jest potrzebne.

Na początku wszystko tutaj jest wyłączone. To, co włączysz, należy do elementu (albo całego modelu) i wtedy każda kombinacja jest rozwiązywana osobno, bo wyników modelu nieliniowego nie wolno sumować.

## Cięgna i pręty tylko ściskane {#cables way large bar}
Jako pracę pręta wybierz {cięgno} albo {ściskany}. Program znajduje pręty, które wyłączają się w danej kombinacji. Luźne i zerwane pokazuje widok {Pręty – stan (cięgna, nośność)}.

![Siły w siatce cięgnowej](cables)

## Nośność pręta {#strength way plastic bar}
Wpisz w palecie nośności Nt, Nc, My, Mz albo granicę plastyczności dla siły osiowej. Po osiągnięciu nośności pręt albo się zrywa i oddaje siłę reszcie, albo uplastycznia się i ją zachowuje. Nadaje się to do sprawdzenia katastrofy postępującej.

## Uplastycznienie materiału {#plastic way plastic bar plate solid}
Włącz {Materiał uplastycznia się} dla prętów, płyt albo brył. Podaj fy i, jeśli chcesz, moduł wzmocnienia H. Grunty uplastyczniają się według φ, c i ψ. W prętach śledzony jest cały przekrój z włóknami, w płytach warstwy, w bryłach każdy punkt.

![Uplastycznienie wspornika stalowego](plastic)

![Uplastycznienie w palecie bryły](plastic-panel)

## Obciążenie przy zniszczeniu {#limit way limit}
Wybierz {Analiza → Nośność graniczna}:

- {Zwiększaj obciążenie do zniszczenia} – obciążenie rośnie ponad pełne; wynikiem jest mnożnik λ,
- {Zmniejszaj wytrzymałość do zniszczenia} – wytrzymałość jest dzielona przez rosnącą liczbę; wynikiem jest współczynnik stateczności, jak dla gruntów.

Wielkość {Mechanizm zniszczenia} pokazuje kształt zniszczenia.

![Mechanizm zniszczenia wspornika](mechanism)

## Zarysowanie betonu {#crack way crack rc}
Włącz {Materiał pęka przy rozciąganiu} dla bryły albo dla płyty pracującej w swojej płaszczyźnie (tarczy). Zbrojenie zamodeluj prętami. Program śledzi rysy jedna po drugiej i pokazuje ich przebieg i szerokość.

![Rysy w tarczy żelbetowej](cracks)

To sposób na obejrzenie pracy detalu, a obliczenia trwają długo. Normową szerokość rys wk wyznacza [wymiarowanie płyt i ścian](rc-plates).

![Szerokość rys w tej samej tarczy](crack-width)

## Kontakt zamiast sklejenia {#contact way contact support}
Zaznacz bryłę albo jej ścianę i włącz {Kontakt zamiast sklejenia}. Podaj współczynnik tarcia i luz, jeśli jest. Części dociskają się wtedy, przesuwają i odrywają. To sposób dla fundamentu na gruncie, bloku na bloku, płyty odrywającej się od podparcia.

![Nacisk pod odrywającym się fundamentem](contact)

![Szczelina pod fundamentem obciążonym mimośrodowo](contact-gap)

## Poślizg pręta w bryle {#bond way bond}
Zaznacz pręty i włącz {Poślizg względem bryły}. To sposób dla wyrywanego zbrojenia, pali, gwoździ i kotew. Wytrzymałość połączenia wynika z pary stykających się materiałów (pręt żebrowany w betonie, dowolny pręt w gruncie) albo wpisujesz własną dla każdej innej pary: naprężenie graniczne i część rosnącą z naciskiem.

![Naprężenie na pobocznicy pala](bond)

![Pal w bryle gruntu](bond-model)

## Duże przemieszczenia {#large way large}
Włącz {Analiza → Duże przemieszczenia}, gdy zmiana kształtu zmienia siły: smukłe ramy, cięgna, membrany, małowyniosłe łuki. Równowaga jest wtedy szukana na odkształconym kształcie. Idealnie prosty słup sam się nie wyboczy, więc dodaj małą imperfekcję albo siłę poprzeczną.

![Siły w małowyniosłej kopule](dome)

## Co można łączyć {#together limit plastic contact bond crack large}
Uplastycznienie, kontakt i poślizg działają razem, także w etapach budowy. Duże przemieszczenia nie działają z kontaktem, poślizgiem ani zarysowaniem; program mówi o tym przed rozpoczęciem obliczeń.
