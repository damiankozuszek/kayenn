=== loads | Obciążenia modelu | przypadek obciążenia siła liniowe powierzchniowe ciśnienie temperatura ciężar własny zadawanie
> Strona opisuje przypadki obciążeń oraz sposoby zadawania sił, ciśnień i temperatury na pręty, płyty i bryły.

![Obciążenia przypadku z legendą](fem-loads)

## Przypadki obciążeń {#cases howto loads}
W trybie {Obciążenia} panel po lewej zawiera listę przypadków. Nowy dodaje {Dodaj przypadek}, podwójne kliknięcie zmienia nazwę, a rodzaj (stałe, użytkowe A–H, śnieg, wiatr, temperatura, wyjątkowe) wybiera się z listy. Od rodzaju zależy, jak przypadek wchodzi do [kombinacji](combinations).

Nowe obciążenie trafia do przypadku wybranego na liście. Ciężar własny konstrukcji jest włączony w jednym z nich.

## Obciążenie całego elementu {#element way loads snow wind imposed bar plate solid}
Należy zaznaczyć pręty, płyty, krawędzie, ściany albo punkty i wpisać wartość w palecie. Sposób ten jest właściwy dla obciążenia obejmującego cały element: użytkowego na stropie albo śniegu na płaskim dachu podanego jedną liczbą.

| Gdzie | Jednostka |
| --- | --- |
| płyta, ściana bryły, okładzina | kN/m² |
| pręt, krawędź | kN/m |
| punkt | kN, kNm |

Kierunki są globalne, więc obciążenie w dół ma ujemne Fz. {Na m² rzutu poziomego} liczy obciążenie na powierzchnię w rzucie, tak jak norma podaje śnieg na połaci.

![Obciążenia liniowe belek jako wykresy](load-lines)

## Obciążenie części elementu {#part way loads snow wind imposed bar plate solid}
Obciążenie rysuje się narzędziem {Siła skupiona}, {Obciążenie liniowe}, {Obszar prostokątny} albo {Dowolny obszar} z menu {Obciążenia}. Sposób ten jest właściwy dla zaspy śnieżnej, pasma pod ścianą albo maszyny. Siatka nie musi mieć tam krawędzi, a obciążenie na linii i na obszarze może się zmieniać liniowo.

## Obciążenie prostopadłe do powierzchni {#normal howto loads wind}
Dla parcia i ssania należy wybrać kierunek prostopadły do powierzchni: plus dociska, minus odrywa. Obciążenie podąża wtedy za nachyleniem każdej powierzchni.

![Parcie wody rosnące z głębokością](load-water)

## Wartość pobrana z projektu {#link way loads snow wind imposed own}
Mały przycisk › przy polu wartości pobiera wartość z przypadku projektu. Sposób ten jest właściwy, gdy obciążenie rozmieszcza użytkownik, lecz jego wartość ma odpowiadać obciążeniu normowemu: {Odśwież pola z wartościami z projektu} aktualizuje wszystkie takie pola po zmianie.

Całe układy śniegu i wiatru można ułożyć jednocześnie – zobacz [Śnieg i wiatr z projektu](loads-project).

## Temperatura {#temperature way loads temperature}
Należy zaznaczyć elementy i wpisać zmianę temperatury, a dla prętów i płyt także różnicę między ich stronami. Przypadek może też korzystać z temperatur z [przepływu ciepła](heat-water). W konstrukcji, która może się swobodnie wydłużać, temperatura nie powoduje sił.

![Temperatura na ścianie zbiornika](load-temp)

## Zmiana i usuwanie obciążeń {#edit howto loads}
Bez zaznaczenia paleta zawiera listę obciążeń przypadku. Kliknięcie wiersza pokazuje obciążenie na modelu; można tam zmienić jego wartość albo je usunąć. Jednakowe obciążenia leżące obok siebie są jednym wierszem. Kliknięcie obciążenia na widoku zaznacza je, a klawisz Delete usuwa.

## Kontrola obciążeń {#verify howto loads reaction}
Błędy w obciążeniach są częstsze niż błędy w analizie. Przed wykorzystaniem wyników zaleca się:

1. wyświetlić każdy przypadek obciążenia i porównać legendę z założonymi wartościami,
2. porównać sumę reakcji każdego przypadku z iloczynem obciążenia i powierzchni,
3. sprawdzić, czy ciężar własny działa dokładnie w jednym przypadku,
4. skontrolować znaki obciążeń na podstawie deformacji.

*Przykład.* Płyta 6 × 5 m grubości 0,20 m z obciążeniem użytkowym 2 kN/m² powinna w przypadku ciężaru własnego dać sumę reakcji $R_z = 6 · 5 · 0,2 · 25 = 150$ kN, a w przypadku użytkowym 60 kN.

## Równoważne siły węzłowe {#nodes algo loads mesh}
Obciążenie rozłożone na powierzchni lub linii zastępuje się siłami w węzłach, które wykonują taką samą pracę na przemieszczeniach elementu:
$$\mathbf{F}_e = \int_{A_e} \mathbf{N}^T \mathbf{p} dA$$ {consistent}
Wypadkowa i moment obciążenia są więc zachowane dokładnie, niezależnie od siatki. Tam, gdzie brzeg obszaru obciążenia przecina elementy, całkuje się tylko pokrytą część.

=== loads-project | Śnieg i wiatr z projektu na modelu | przeniesienie obciążeń normowych strefy pola dach ściany dopasowanie odśwież
> Przypadek śniegu lub wiatru wyznaczony według normy przenosi się na płyty, okładziny i pręty modelu z zachowaniem podziału na pola.

## Śnieg z projektu na modelu {#snow way snow loads}
W oknie obliczeń należy wybrać {Obciążenia → Śnieg zgodnie z normą} i wskazać przypadek śniegu z projektu. Program ułoży wszystkie jego strefy i zaspy na dachu modelu. Sposób ten jest właściwy, gdy dach ma jeden z kształtów normowych; zaspy są wtedy rozmieszczane bez rysowania.

![Śnieg z projektu na dachu hali](hall-snow)

## Wiatr z projektu na modelu {#wind way wind loads}
Należy wybrać {Obciążenia → Wiatr zgodnie z normą} i wskazać przypadek wiatru. Każde pole ścian i dachu trafia na swoją powierzchnię, razem z wybranym ciśnieniem wewnętrznym. Należy powtórzyć to dla każdego kierunku wiatru.

![Wiatr z projektu na ścianach i dachu](hall-wind)

## Dopasowanie budynku do modelu {#fit howto snow wind loads}
Położenie program ustala automatycznie. Gdy model jest obrócony albo ma inny kształt, położenie można skorygować na jeden z dwóch sposobów:

- obrót o 90° oraz środek rzutu i poziom terenu,
- **dopasowanie punktami** – wskazanie narożnika budynku i odpowiadającego mu narożnika modelu, co najmniej trzy pary.

Obciążenia trafiają na płyty i okładziny leżące w płaszczyznach dachu i ścian. Pręty można dodać, zaznaczając je.

## Po zmianie w projekcie {#refresh howto snow wind loads}
Powiązanie jest trwałe: po zmianie wymiarów albo strefy w projekcie {Odśwież obciążenia z projektu} układa obciążenia na nowo. Położenie i dopasowanie są zapamiętane.

=== loads-cfd | Wiatr i śnieg z symulacji (CFD) | cfd symulacja opływ powietrza zawiewanie tunel aerodynamiczny nietypowy budynek
> Opływ rzeczywistego kształtu modelu przez powietrze symuluje się numerycznie i przekształca w przypadki obciążenia wiatrem i śniegiem nawianym.

![Ciśnienie wiatru z symulacji](wind-cfd)

## Wiatr z symulacji {#wind way wind cfd loads}
Należy wybrać {Obciążenia → Wiatr CFD}. Program symuluje porywisty wiatr wokół modelu i dodaje przypadki obciążeń dla wybranych kierunków. Sposób ten jest właściwy dla kształtów nieobjętych normą, dla części osłaniających się nawzajem oraz dla kratownic i wież.

1. Sprawdzić, czy model ma powierzchnie zatrzymujące wiatr: płyty, bryły albo [okładziny](claddings). Odsłonięte pręty program rozpoznaje automatycznie.
2. Ustawić strefę, wysokość i teren; poziom gruntu jest zaproponowany.
3. Wybrać kierunki. Domyślnie jest ich osiem, co 45°, bo kształt mocny wzdłuż osi może być słaby przy wietrze ukośnym.
4. Wybrać, czy budynek jest zamknięty. Dla zamkniętego powstają przypadki z cpi = +0,2 i −0,3.
5. Wybrać dokładność i uruchomić. Symulacja działa w tle; można dalej pracować.

![Obliczony wiatr na dwóch budynkach](wind-map)

![Ustawienia symulacji wiatru](wind-cfd-panel)

## Śnieg z symulacji {#snow way snow cfd loads}
Należy wybrać {Obciążenia → Śnieg CFD}. Program symuluje opad, przenoszenie i osadzanie się śniegu w obliczonym polu wiatru; dodaje jeden przypadek równomierny i zaspy dla wybranych kierunków. Sposób ten jest właściwy dla dachów o wielu poziomach, z koszami i przeszkodami. Model musi mieć powierzchnie; same pręty nie wystarczą.

![Zaspy śnieżne z symulacji](snow-cfd)

Należy włączyć barierki, jeśli śnieg nie może się zsunąć. Wiatru w czasie opadu się nie wybiera: program szuka prędkości, przy której zaspy są największe.

![Śnieg równomierny i z zaspami](snow-maps)

## Dokładność {#accuracy concept cfd}
Gęstsza siatka odwzorowuje mniejsze szczegóły kosztem czasu: dwukrotne zmniejszenie komórek zwiększa nakład obliczeń około szesnastokrotnie. Należy zacząć od szybkiego ustawienia, a najdokładniejszego użyć do ostatecznego wyniku. Szczegóły mniejsze od komórki nie są odwzorowywane.

## Dopuszczalność stosowania wyników w projekcie {#allowed limit cfd snow wind}
PN-EN 1991-1-4, 1.5 dopuszcza dla wiatru sprawdzone metody numeryczne; PN-EN 1991-1-3, 1.5 wymaga dla śniegu uzgodnienia z inwestorem i właściwymi władzami. Tam, gdzie pozwala na to kształt, wynik należy porównać z normą. Symulacja nie obejmuje sąsiednich budynków ani wzgórz, a współczynnik konstrukcyjny wynosi 1. Trzy porównania walidacyjne przekroczyły tolerancję – zobacz [Sprawdzenie programu](validation).

Metodę opisują strony [Wiatr z symulacji](algo-cfd-wind) i [Śnieg z symulacji](algo-cfd-snow).

## Ocena wyników {#judge howto cfd snow wind}
^ Kontrole zalecane po symulacji
| Kontrola | Oczekiwany wynik |
| --- | --- |
| ściana nawietrzna, środek wysokości | $c_{pe}$ około 0,7–0,9 |
| ściana zawietrzna | ssanie, $c_{pe}$ około od −0,3 do −0,7 |
| budynek symetryczny, przeciwne kierunki | mapy symetryczne w granicach dokładności symulacji |
| siła całkowita | tego samego rzędu co z normy dla podobnego prostopadłościanu |
| powtórzenie z większą dokładnością | różnice poniżej około 10 % na dużych powierzchniach |
| równomierny przypadek śniegu | $0,8 s_k$ na dachach o małym nachyleniu |

Jeżeli wynik znacznie odbiega od oczekiwanego bez fizycznego wyjaśnienia, należy najpierw skontrolować model: najczęstszymi przyczynami są niedomknięte ściany, części cieńsze od komórki siatki i poziom terenu.

=== combinations | Kombinacje obciążeń | kombinacja sgn sgu str equ geo 6.10 współczynnik częściowy psi obwiednia
> Kombinacje oddziaływań według PN-EN 1990 powstają na podstawie rodzajów przypadków obciążeń. Listę można uzupełnić własnymi.

## Generowanie kombinacji {#generate way combo}
Należy nadać każdemu przypadkowi rodzaj i kliknąć {Generuj kombinacje}. Lista jest następnie automatycznie aktualizowana po każdej zmianie przypadków.

| Zestaw | Do czego |
| --- | --- |
| {Nośność (STR)} | wytrzymałość, wyrażenia 6.10a i 6.10b (albo 6.10) |
| {Równowaga (EQU)} | wywrócenie |
| {Podłoże (GEO)} | grunt |
| {Wyjątkowa} | sytuacje wyjątkowe |
| {Charakterystyczna}, {Częsta}, {Quasi-stała} | ugięcia, rysy, komfort |

![Przypadki obciążeń i kombinacje w palecie](cases-panel)

## Przypadki działające razem i wykluczające się {#groups howto combo}
Przypadki śniegu wykluczają się nawzajem, podobnie przypadki wiatru, można więc zdefiniować kilka układów. Obciążenia użytkowe są swobodne: każde może nie wystąpić. Przypadki w tej samej grupie działają razem, a w różnych grupach wykluczają się.

Przypadki stałe w różnych grupach mają osobne współczynniki częściowe, korzystne i niekorzystne.

## Własna kombinacja {#own way combo}
Należy kliknąć {Dodaj własną} i wpisać mnożniki przypadków. Zmiana listy automatycznej nie wpływa na własne kombinacje.

## Obwiednie {#envelope howto combo results}
W wynikach należy wybrać obwiednię zamiast jednej kombinacji: każde miejsce pokazuje wtedy największą albo najmniejszą wartość ze wszystkich kombinacji danej klasy i kombinację, która ją daje.

Współczynniki i zasady są na stronie [Kombinacje i obwiednie](algo-combinations).

![Obwiednia momentów ramy](envelope)

## Wybór kombinacji {#which ref combo}
^ Kombinacje właściwe dla danego sprawdzenia
| Sprawdzenie | Kombinacja |
| --- | --- |
| nośność i stateczność elementów | {Nośność (STR)} |
| wywrócenie, odrywanie, utrata równowagi | {Równowaga (EQU)} |
| nośność podłoża, stateczność zboczy | {Podłoże (GEO)} |
| wyjątkowy śnieg, uderzenie, pożar | {Wyjątkowa} |
| naprężenia w betonie, ugięcie stali i drewna | {Charakterystyczna} |
| szerokość rys, długotrwałe ugięcie betonu | {Quasi-stała} |

Moduły wymiarowania same wybierają właściwe kombinacje. Wybór ma znaczenie przy odczytywaniu wyników i dodawaniu ich do raportu.

=== pattern-loads | Obciążenia użytkowe strefami | szachownica przęsła najniekorzystniejszy układ co drugie przęsło
> Obciążenie użytkowe ustawia się na wybranych przęsłach tak, aby otrzymać ekstremalne siły wewnętrzne wymagane przez PN-EN 1991-1-1, 6.2.1.

## Włączenie stref {#on way imposed loads combo pattern}
Należy wybrać {Obciążenia → Obciążenia użytkowe strefami} i włączyć je. Program dzieli stropy i belki na przęsła i dodaje układy do kombinacji. Sposób ten jest właściwy dla płyt i belek ciągłych, w których pełne obciążenie zaniża momenty przęsłowe.

![Strop podzielony na strefy](pattern-slab)

## Poprawienie podziału {#division howto imposed loads pattern}
Strefy można pokazać na modelu. Strefy przenoszące jedno obciążenie można połączyć, a strefę podzielić własną linią; {Auto} wraca do podziału programu. Pojedynczy przypadek można zostawić bez podziału.

## Tworzone układy obciążenia {#arrangements algo imposed combo pattern}
PN-EN 1991-1-1, 6.2.1 traktuje obciążenie użytkowe jednej kondygnacji jako swobodne i pozwala pozostałe obciążyć w całości. Dla każdej kondygnacji program tworzy:

- pełne obciążenie (zawsze, potrzebne dla słupów i ścian),
- co drugi rząd przęseł, w obu kierunkach, po dwa warianty,
- szachownicę, dwa warianty,
- dwa sąsiednie rzędy przy podporze, dalej co drugi – dla największego momentu podporowego,
- dla nieregularnych rzutów układy, które raz pomijają każdą strefę i raz obciążają każdą parę sąsiadów.

Układy wykluczają się wzajemnie. Liczba kombinacji szybko rośnie, dlatego wyniki najlepiej odczytywać na [obwiedniach](combinations#envelope).

![Przykładowe układy na stropie o 4 × 3 przęsłach](svg:pattern)

## Znaczenie układu obciążenia {#example concept combo pattern}
Dla belki ciągłej o dwóch równych przęsłach z obciążeniem użytkowym $q$:

^ Ekstremalne momenty w belce dwuprzęsłowej
| Układ | Moment przęsłowy | Moment podporowy |
| --- | --- | --- |
| obciążone oba przęsła | $0,070 q L^2$ | $-0,125 q L^2$ |
| obciążone jedno przęsło | $0,096 q L^2$ | $-0,063 q L^2$ |

Obciążenie całości jednocześnie zaniża moment przęsłowy o 27 %. Wpływ ten jest tym większy, im mniejszy jest udział obciążenia stałego. W płycie jednoprzęsłowej układ nie ma znaczenia i funkcji nie trzeba włączać.
