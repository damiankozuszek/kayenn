=== analyses | Rodzaje analizy | analiza obliczenia uruchomienie statyka wyboczenie drgania własne częstotliwość przerwij
> Strona przedstawia dostępne rodzaje analizy, kryteria ich wyboru oraz kontrolę wykonanych obliczeń.

## Wybór analizy i uruchomienie {#run howto analysis}
Należy wybrać {Analiza → Rodzaj analizy} i kliknąć {Oblicz}. Liczona jest tylko wybrana analiza; wyniki pozostałych są zachowywane do czasu zmiany modelu.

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
Należy wybrać {Wyboczenie}, aby wyznaczyć mnożnik αcr i postać wyboczenia dla każdego przypadku i kombinacji. αcr = 3,5 oznacza, że obciążenie mogłoby wzrosnąć 3,5 raza, zanim sprężysta konstrukcja straci stateczność. Przy dużym αcr wpływ przechyłu można pominąć; PN-EN 1993-1-1 stawia granicę na 10 dla analizy sprężystej.

![Wyboczenie blachownicy](buckling)

Analiza nie uwzględnia imperfekcji ani uplastycznienia, więc αcr jest oszacowaniem górnym, a nie nośnością. Na jej podstawie wyznacza się także długości wyboczeniowe do [wymiarowania stali](steel) i drewna.

![Cztery pierwsze postacie wyboczenia](buckling-shapes)

## Drgania własne {#modal way modal}
Należy wybrać {Częstotliwość drgań własnych} i liczbę postaci. Masa elementów jest liczona zawsze; masę innych obciążeń dodaje się, wpisując mnożnik przy przypadku, na przykład 0,3 dla użytkowego.

![Pierwsza postać drgań kładki](modal)

Wielkość postaci nie ma związku z rzeczywistymi przemieszczeniami; znaczenie mają tylko kształt i częstotliwość.

![Cztery pierwsze postacie drgań](modal-shapes)

## Komunikaty zatrzymujące obliczenia {#errors howto analysis trouble}
- **Mechanizm** – część konstrukcji może się przemieszczać bez oporu; zobacz [Podpory](supports#mechanism).
- **Brak ciężaru własnego** – program pyta, czy liczyć dalej, bo ciężaru konstrukcji nie ma w żadnym przypadku.
- **Brak równowagi** – w obliczeniach nieliniowych obciążenie przekracza nośność. Wynik podaje osiągnięty mnożnik.

{Analiza → Przerwij obliczenia} zatrzymuje trwające obliczenia.

## Czas obliczeń {#time concept analysis mesh}
Statyka liniowa jest szybka, ponieważ macierz rozkłada się jeden raz dla wszystkich przypadków. Najbardziej czasochłonne są modele z bryłami. W analizie nieliniowej każdą kombinację rozwiązuje się osobno, krok po kroku, dlatego model i miarodajne kombinacje należy najpierw ustalić w obliczeniach liniowych.

## Kryteria wyboru analizy {#choice concept analysis nonlinear}
^ Kiedy statyka liniowa nie wystarcza
| Sytuacja | Analiza |
| --- | --- |
| smukła rama, $\alpha_{cr} < 10$ | wyboczenie, a następnie duże przemieszczenia z imperfekcjami |
| cięgna, stężenia ze smukłych prętów | pręty bez ściskania |
| fundament, który może się odrywać, części jedynie stykające się | kontakt |
| nośność po uplastycznieniu | materiał uplastyczniający się, obciążenie niszczące |
| szczegół żelbetowy z rysami | zarysowanie |
| podpora lub cięgno dodane w trakcie budowy | etapy budowy |
| strop lub kładka wzbudzane przez ludzi | drgania własne |
| skrępowana konstrukcja na słońcu, mrozie lub w pożarze | przepływ ciepła i obciążenie temperaturą |

W każdym przypadku warto zacząć od statyki liniowej. Szybko ujawnia ona błędy modelu, a jej wynik jest odniesieniem dla obliczeń nieliniowych.

## Kontrola wykonanych obliczeń {#verify howto analysis results}
1. **Równowaga** – suma reakcji jest równa sumie obciążeń w każdym przypadku.
2. **Deformacja** – jej kształt i wielkość są zgodne z oczekiwaniami; żadna część nie jest odłączona.
3. **Rząd wielkości** – główne siły porównuje się z prostym schematem, np. $q L^2 / 8$.
4. **Symetria** – symetryczny model z symetrycznym obciążeniem daje symetryczne wyniki.
5. **Siatka** – dwukrotne zmniejszenie elementów nie zmienia wyników istotnych dla projektu (zob. [Siatka](mesh#study)).
6. **Komunikaty** – rozpatrzono wszystkie ostrzeżenia programu.

Równowagę rozwiązania program sprawdza sam; nie może natomiast ocenić, czy model odpowiada konstrukcji.

=== nonlinear | Obliczenia nieliniowe | nieliniowe plastyczne uplastycznienie cięgno kontakt tarcie rysa zarysowanie poślizg przyczepność duże przemieszczenia zniszczenie nośność graniczna
> Nieliniową pracę – cięgien, materiałów uplastyczniających się i pękających, kontaktu, poślizgu i dużych przemieszczeń – włącza się osobno dla wybranych elementów.

Początkowo wszystkie opcje nieliniowe są wyłączone. Włączona opcja dotyczy wybranego elementu (albo całego modelu); każdą kombinację rozwiązuje się wtedy osobno, ponieważ wyników modelu nieliniowego nie wolno sumować.

## Cięgna i pręty tylko ściskane {#cables way large bar}
Jako pracę pręta należy wybrać {cięgno} albo {ściskany}. Program znajduje pręty, które wyłączają się w danej kombinacji. Pręty luźne i zerwane pokazuje widok {Pręty – stan (cięgna, nośność)}.

![Siły w siatce cięgnowej](cables)

## Nośność pręta {#strength way plastic bar}
Należy wpisać w palecie nośności Nt, Nc, My, Mz albo granicę plastyczności dla siły osiowej. Po osiągnięciu nośności pręt albo się zrywa i przekazuje siłę pozostałym elementom, albo uplastycznia się i ją zachowuje. Nadaje się to do sprawdzenia katastrofy postępującej.

## Uplastycznienie materiału {#plastic way plastic bar plate solid}
Należy włączyć {Materiał uplastycznia się} dla prętów, płyt albo brył. Należy podać fy i opcjonalnie moduł wzmocnienia H. Grunty uplastyczniają się według φ, c i ψ. W prętach śledzony jest cały przekrój z włóknami, w płytach warstwy, w bryłach każdy punkt.

![Uplastycznienie wspornika stalowego](plastic)

![Uplastycznienie w palecie bryły](plastic-panel)

## Obciążenie przy zniszczeniu {#limit way limit}
Należy wybrać {Analiza → Nośność graniczna}:

- {Zwiększaj obciążenie do zniszczenia} – obciążenie rośnie ponad pełne; wynikiem jest mnożnik λ,
- {Zmniejszaj wytrzymałość do zniszczenia} – wytrzymałość jest dzielona przez rosnącą liczbę; wynikiem jest współczynnik stateczności, jak dla gruntów.

Wielkość {Mechanizm zniszczenia} pokazuje kształt zniszczenia.

![Mechanizm zniszczenia wspornika](mechanism)

## Zarysowanie betonu {#crack way crack rc}
Należy włączyć {Materiał pęka przy rozciąganiu} dla bryły albo dla płyty pracującej w swojej płaszczyźnie (tarczy). Zbrojenie zamodelować prętami. Program śledzi rysy jedna po drugiej i pokazuje ich przebieg i szerokość.

![Rysy w tarczy żelbetowej](cracks)

Analiza ta służy do oceny pracy detalu; czas obliczeń jest znaczny. Normową szerokość rys wk wyznacza [wymiarowanie płyt i ścian](rc-plates).

![Szerokość rys w tej samej tarczy](crack-width)

## Kontakt zamiast sklejenia {#contact way contact support}
Należy zaznaczyć bryłę albo jej ścianę i włączyć {Kontakt zamiast sklejenia}. Należy podać współczynnik tarcia i ewentualny luz. Części mogą wtedy naciskać na siebie, przesuwać się i odrywać. Sposób ten jest właściwy dla fundamentu na gruncie, bloku na bloku, płyty odrywającej się od podparcia.

![Nacisk pod odrywającym się fundamentem](contact)

![Szczelina pod fundamentem obciążonym mimośrodowo](contact-gap)

## Poślizg pręta w bryle {#bond way bond}
Należy zaznaczyć pręty i włączyć {Poślizg względem bryły}. Sposób ten jest właściwy dla wyrywanego zbrojenia, pali, gwoździ i kotew. Wytrzymałość połączenia wynika z pary stykających się materiałów (pręt żebrowany w betonie, dowolny pręt w gruncie) a dla każdej innej pary podaje ją użytkownik: naprężenie graniczne i część rosnącą z naciskiem.

![Naprężenie na pobocznicy pala](bond)

![Pal w bryle gruntu](bond-model)

## Duże przemieszczenia {#large way large}
Należy włączyć {Analiza → Duże przemieszczenia}, gdy zmiana kształtu zmienia siły: smukłe ramy, cięgna, membrany, małowyniosłe łuki. Równowaga jest wtedy szukana na odkształconym kształcie. Idealnie prosty słup nie ulega w obliczeniach wyboczeniu, dlatego należy wprowadzić małą imperfekcję albo siłę poprzeczną.

![Siły w małowyniosłej kopule](dome)

## Co można łączyć {#together limit plastic contact bond crack large}
Uplastycznienie, kontakt i poślizg działają razem, także w etapach budowy. Duże przemieszczenia nie działają z kontaktem, poślizgiem ani zarysowaniem; program informuje o tym przed rozpoczęciem obliczeń.

## Zalecane postępowanie {#order howto nonlinear analysis}
1. Obliczyć model jako liniowy i skontrolować równowagę, podpory i obciążenia.
2. Włączać po jednym rodzaju nieliniowości i porównywać zmianę wyników.
3. Ograniczyć obliczenia do istotnych kombinacji; każda jest rozwiązywana osobno.
4. Sprawdzić końcowy mnożnik obciążenia. Jeżeli jest mniejszy od 1, pełnego obciążenia nie osiągnięto, a wyniki odpowiadają podanemu mnożnikowi.
5. Powtórzyć decydujące obliczenia z gęstszą siatką.

Wyników obliczeń nieliniowych nie wolno dodawać ani mnożyć przez współczynniki. Kombinację oblicza się w całości, ze współczynnikami częściowymi przyłożonymi już do obciążeń.

^ Interpretacja zakończenia obliczeń
| Wynik | Znaczenie |
| --- | --- |
| $\lambda = 1$ | pełne obciążenie jest w równowadze |
| $\lambda < 1$, przemieszczenia szybko rosną | nośność konstrukcji została wyczerpana |
| $\lambda < 1$ bez szybkiego wzrostu | trudności numeryczne; wartość jest oszacowaniem dolnym |
| $\lambda > 1$ przy opcji {Nośność graniczna} | zapas obciążenia do zniszczenia |
