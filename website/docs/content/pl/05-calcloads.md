=== loads | Obciążenia modelu | przypadek obciążenia siła liniowe powierzchniowe ciśnienie temperatura ciężar własny zadawanie
> Przypadki obciążeń i wszystkie sposoby zadania obciążeń na pręty, płyty i bryły.

![Obciążenia przypadku z legendą](fem-loads)

## Przypadki obciążeń {#cases howto loads}
W trybie {Obciążenia} panel po lewej wypisuje przypadki. Nowy dodaje {Dodaj przypadek}, podwójne kliknięcie zmienia nazwę, a rodzaj (stałe, użytkowe A–H, śnieg, wiatr, temperatura, wyjątkowe) wybiera się z listy. Od rodzaju zależy, jak przypadek wchodzi do [kombinacji](combinations).

Nowe obciążenie trafia do przypadku wybranego na liście. Ciężar własny konstrukcji jest włączony w jednym z nich.

## Obciążenie całego elementu {#element way loads snow wind imposed bar plate solid}
Zaznacz pręty, płyty, krawędzie, ściany albo punkty i wpisz wartość w palecie. To sposób dla obciążenia, które obejmuje cały element: użytkowego na stropie albo śniegu na płaskim dachu podanego jedną liczbą.

| Gdzie | Jednostka |
| --- | --- |
| płyta, ściana bryły, okładzina | kN/m² |
| pręt, krawędź | kN/m |
| punkt | kN, kNm |

Kierunki są globalne, więc obciążenie w dół ma ujemne Fz. {Na m² rzutu poziomego} liczy obciążenie na powierzchnię w rzucie, tak jak norma podaje śnieg na połaci.

![Obciążenia liniowe belek jako wykresy](load-lines)

## Obciążenie części elementu {#part way loads snow wind imposed bar plate solid}
Narysuj je narzędziem {Siła skupiona}, {Obciążenie liniowe}, {Obszar prostokątny} albo {Dowolny obszar} z menu {Obciążenia}. To sposób dla zaspy śnieżnej, pasma pod ścianą albo maszyny. Siatka nie musi mieć tam krawędzi, a obciążenie na linii i na obszarze może się zmieniać liniowo.

## Obciążenie prostopadłe do powierzchni {#normal howto loads wind}
Dla parcia i ssania wybierz kierunek prostopadły do powierzchni: plus dociska, minus odrywa. Obciążenie podąża wtedy za nachyleniem każdej powierzchni.

![Parcie wody rosnące z głębokością](load-water)

## Wartość pobrana z projektu {#link way loads snow wind imposed own}
Mały przycisk › przy polu wartości bierze liczbę z przypadku projektu. To sposób, gdy obciążenie układasz sam, ale jego wartość ma podążać za obciążeniem normowym: {Odśwież pola z wartościami z projektu} aktualizuje wszystkie takie pola po zmianie.

Całe układy śniegu i wiatru można ułożyć naraz – zobacz [Śnieg i wiatr z projektu](loads-project).

## Temperatura {#temperature way loads temperature}
Zaznacz elementy i wpisz zmianę temperatury, a dla prętów i płyt także różnicę między ich stronami. Przypadek może też wziąć temperatury z [przepływu ciepła](heat-water). W konstrukcji, która może się swobodnie wydłużać, temperatura nie powoduje sił.

![Temperatura na ścianie zbiornika](load-temp)

## Zmiana i usuwanie obciążeń {#edit howto loads}
Bez zaznaczenia paleta wypisuje obciążenia przypadku. Kliknij wiersz, żeby zobaczyć obciążenie na modelu, zmień tam jego wartość albo je usuń. Jednakowe obciążenia leżące obok siebie są jednym wierszem. Kliknięcie obciążenia na widoku zaznacza je, a klawisz Delete usuwa.

=== loads-project | Śnieg i wiatr z projektu na modelu | przeniesienie obciążeń normowych strefy pola dach ściany dopasowanie odśwież
> Przypadek śniegu albo wiatru z projektu układa się na płytach, okładzinach i prętach modelu, pole po polu.

## Śnieg z projektu na modelu {#snow way snow loads}
W oknie obliczeń wybierz {Obciążenia → Śnieg zgodnie z normą} i wskaż przypadek śniegu z projektu. Program ułoży wszystkie jego strefy i zaspy na dachu modelu. To sposób, gdy dach ma jeden z kształtów z normy, a zaspy mają trafić we właściwe miejsca bez rysowania.

![Śnieg z projektu na dachu hali](hall-snow)

## Wiatr z projektu na modelu {#wind way wind loads}
Wybierz {Obciążenia → Wiatr zgodnie z normą} i wskaż przypadek wiatru. Każde pole ścian i dachu trafia na swoją powierzchnię, razem z wybranym ciśnieniem wewnętrznym. Powtórz to dla każdego kierunku wiatru.

![Wiatr z projektu na ścianach i dachu](hall-wind)

## Dopasowanie budynku do modelu {#fit howto snow wind loads}
Program najpierw próbuje sam znaleźć położenie. Gdy model jest obrócony albo ma inny kształt, popraw je na jeden z dwóch sposobów:

- obrót o 90° oraz środek rzutu i poziom terenu,
- **dopasowanie punktami** – kliknij narożnik budynku i ten sam narożnik modelu, co najmniej trzy pary.

Obciążenia trafiają na płyty i okładziny leżące w płaszczyznach dachu i ścian. Pręty można dodać, zaznaczając je.

## Po zmianie w projekcie {#refresh howto snow wind loads}
Powiązanie zostaje: po zmianie wymiarów albo strefy w projekcie {Odśwież obciążenia z projektu} układa obciążenia na nowo. Położenie i dopasowanie są zapamiętane.

=== loads-cfd | Wiatr i śnieg z symulacji (CFD) | cfd symulacja opływ powietrza zawiewanie tunel aerodynamiczny nietypowy budynek
> Program oblicza opływ powietrza wokół prawdziwego kształtu modelu i zamienia go na przypadki obciążenia wiatrem i zawianym śniegiem.

![Ciśnienie wiatru z symulacji](wind-cfd)

## Wiatr z symulacji {#wind way wind cfd loads}
Wybierz {Obciążenia → Wiatr CFD}. Program symuluje porywisty wiatr wokół modelu i dodaje przypadki obciążeń dla wybranych kierunków. To sposób dla kształtów, których norma nie opisuje, dla części osłaniających się nawzajem oraz dla kratownic i wież.

1. Sprawdź, czy model ma powierzchnie zatrzymujące wiatr: płyty, bryły albo [okładziny](claddings). Odsłonięte pręty program znajduje sam.
2. Ustaw strefę, wysokość i teren; poziom gruntu jest zaproponowany.
3. Wybierz kierunki. Domyślnie jest ich osiem, co 45°, bo kształt mocny wzdłuż osi może być słaby przy wietrze ukośnym.
4. Wybierz, czy budynek jest zamknięty. Zamknięty dostaje przypadki z cpi = +0,2 i −0,3.
5. Wybierz dokładność i uruchom. Symulacja działa w tle; można dalej pracować.

![Obliczony wiatr na dwóch budynkach](wind-map)

![Ustawienia symulacji wiatru](wind-cfd-panel)

## Śnieg z symulacji {#snow way snow cfd loads}
Wybierz {Obciążenia → Śnieg CFD}. Program pozwala śniegowi padać, przemieszczać się i osiadać w obliczonym wietrze; dodaje jeden przypadek równomierny i zaspy dla wybranych kierunków. To sposób dla dachów o wielu poziomach, z koszami i przeszkodami. Model musi mieć powierzchnie; same pręty nie wystarczą.

![Zaspy śnieżne z symulacji](snow-cfd)

Włącz barierki, jeśli śnieg nie może się zsunąć. Wiatru w czasie opadu się nie wybiera: program szuka prędkości, przy której zaspy są największe.

![Śnieg równomierny i z zaspami](snow-maps)

## Dokładność {#accuracy concept cfd}
Gęstsza siatka widzi mniejsze szczegóły i liczy dłużej: komórki o połowę mniejsze to około szesnaście razy więcej pracy. Zacznij od szybkiego ustawienia, a najdokładniejszego użyj do ostatecznego wyniku. Szczegółów mniejszych od komórki symulacja nie widzi.

## Czy te obciążenia można przyjąć w projekcie? {#allowed limit cfd snow wind}
PN-EN 1991-1-4, 1.5 dopuszcza dla wiatru sprawdzone metody numeryczne; PN-EN 1991-1-3, 1.5 wymaga dla śniegu uzgodnienia z inwestorem i właściwymi władzami. Tam, gdzie kształt na to pozwala, porównaj wynik z normą. W symulacji nie ma sąsiednich budynków ani wzgórz, a współczynnik konstrukcyjny wynosi 1. Trzy porównania z naszego sprawdzenia przekroczyły tolerancję – zobacz [Sprawdzenie programu](validation).

Metodę opisują strony [Wiatr z symulacji](algo-cfd-wind) i [Śnieg z symulacji](algo-cfd-snow).

=== combinations | Kombinacje obciążeń | kombinacja sgn sgu str equ geo 6.10 współczynnik częściowy psi obwiednia
> Lista kombinacji według PN-EN 1990 wynika sama z rodzajów przypadków; można dodać własne.

## Generowanie kombinacji {#generate way combo}
Nadaj każdemu przypadkowi rodzaj i kliknij {Generuj kombinacje}. Lista podąża potem sama za każdą zmianą przypadków.

| Zestaw | Do czego |
| --- | --- |
| {Nośność (STR)} | wytrzymałość, wyrażenia 6.10a i 6.10b (albo 6.10) |
| {Równowaga (EQU)} | wywrócenie |
| {Podłoże (GEO)} | grunt |
| {Wyjątkowa} | sytuacje wyjątkowe |
| {Charakterystyczna}, {Częsta}, {Quasi-stała} | ugięcia, rysy, komfort |

![Przypadki obciążeń i kombinacje w palecie](cases-panel)

## Przypadki działające razem i wykluczające się {#groups howto combo}
Przypadki śniegu wykluczają się nawzajem, podobnie przypadki wiatru, więc można bez obaw dodać kilka układów. Obciążenia użytkowe są swobodne: każdego może nie być. Ta sama grupa sprawia, że przypadki działają razem, a różne grupy – że się wykluczają.

Przypadki stałe w różnych grupach mają osobne współczynniki częściowe, korzystne i niekorzystne.

## Własna kombinacja {#own way combo}
Kliknij {Dodaj własną} i wpisz mnożniki przypadków. Własne kombinacje zostają, gdy lista automatyczna się zmienia.

## Obwiednie {#envelope howto combo results}
W wynikach wybierz obwiednię zamiast jednej kombinacji: każde miejsce pokazuje wtedy największą albo najmniejszą wartość ze wszystkich kombinacji danej klasy i kombinację, która ją daje.

Współczynniki i zasady są na stronie [Kombinacje i obwiednie](algo-combinations).

![Obwiednia momentów ramy](envelope)

=== pattern-loads | Obciążenia użytkowe strefami | szachownica przęsła najniekorzystniejszy układ co drugie przęsło
> Obciążenie użytkowe staje na tych przęsłach, na których jest najgorsze, zamiast wszędzie naraz.

## Włączenie stref {#on way imposed loads combo pattern}
Wybierz {Obciążenia → Obciążenia użytkowe strefami} i włącz je. Program dzieli stropy i belki na przęsła i dodaje układy do kombinacji. To sposób dla płyt i belek ciągłych, w których pełne obciążenie daje za małe momenty przęsłowe.

![Strop podzielony na strefy](pattern-slab)

## Poprawienie podziału {#division howto imposed loads pattern}
Strefy można pokazać na modelu. Połącz strefy, które niosą jedno obciążenie, albo przetnij strefę własną linią; {Auto} wraca do podziału programu. Pojedynczy przypadek można zostawić bez podziału.

## Jakie układy powstają {#arrangements algo imposed combo pattern}
PN-EN 1991-1-1, 6.2.1 traktuje obciążenie użytkowe jednej kondygnacji jako swobodne i pozwala pozostałe obciążyć w całości. Dla każdej kondygnacji program tworzy:

- pełne obciążenie (zawsze, potrzebne dla słupów i ścian),
- co drugi rząd przęseł, w obu kierunkach, po dwa warianty,
- szachownicę, dwa warianty,
- dwa sąsiednie rzędy przy podporze, dalej co drugi – dla największego momentu podporowego,
- dla nieregularnych rzutów układy, które raz pomijają każdą strefę i raz obciążają każdą parę sąsiadów.

Działa tylko jeden układ naraz. Liczba kombinacji szybko rośnie, więc wyniki czytaj na [obwiedniach](combinations#envelope).

![Przykładowe układy na stropie o 4 × 3 przęsłach](svg:pattern)
