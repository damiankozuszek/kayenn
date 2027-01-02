=== stages | Etapy budowy | fazy budowy kolejność montaż podparcie montażowe naciąg wykop dodaj usuń
> Części, podpory, naciągane cięgna i obciążenia, które pojawiają się i znikają; każdy etap zaczyna od stanu, jaki zostawił poprzedni.

![Most podwieszony w jednym z etapów](stages)

## Przygotowanie etapów {#set way stages}
Wybierz {Analiza → Rodzaj analizy → Etapy budowy}. Pojawi się panel z listą etapów. To sposób, gdy kolejność prac zmienia siły: podparcia montażowe, wykopy, naciągane wanty, stropy zespolone.

1. Dodaj etap i nadaj mu nazwę.
2. Zaznacz elementy albo podpory i określ, czy w tym etapie się pojawiają, czy znikają.
3. Dla każdego przypadku podaj mnożnik, z jakim działa od tego etapu.
4. W razie potrzeby wpisz naciąg cięgien i prętów. Po etapie ich długość jest ustalona, a siła zmienia się razem z konstrukcją.
5. Kliknij {Oblicz}. W wynikach wybierz etap.

Elementu, który pojawia się w którymś etapie, wcześniej nie ma. Elementy nigdzie nie wymienione są od początku.

![Lista etapów i to, co pojawia się w wybranym](stages-panel)

![Cztery chwile budowy mostu](stages-series)

## O czym pamiętać {#notes concept stages}
- Nowy element przychodzi bez naprężeń. Nowe pręty i płyty są przedłużeniem odkształconej części, do której dochodzą.
- Podpora dodana później trzyma miejsce, w którym konstrukcja się znalazła, a nie pierwotne.
- {Przemieszczenia od tego etapu} liczy przemieszczenia od początku tego etapu, na przykład osiadanie po wybudowaniu ściany.
- {Pokaż tylko to, co jest w tym etapie} ukrywa resztę.

## Czego etapy nie obejmują {#limits limit stages}
Czas nie jest śledzony: nie ma pełzania, skurczu, dojrzewania betonu ani konsolidacji gruntu. Kombinacje, zarysowanie i duże przemieszczenia nie działają w etapach. Metodę opisuje strona [Etapy budowy – metoda](algo-stages).

=== heat-water | Przepływ ciepła i woda w gruncie | ciepło temperatura mostek cieplny pożar izolacja filtracja zwierciadło wody gruntowej zapora odwodnienie
> Dwie dodatkowe analizy na tym samym modelu: temperatury w konstrukcji, ustalone albo w czasie, oraz woda przesączająca się przez grunt.

## Przepływ ciepła {#heat way heat temperature}
Wybierz {Analiza → Rodzaj analizy → Przepływ ciepła} i nadaj warunki powierzchniom, krawędziom, punktom albo elementom:

- stała temperatura,
- wymiana z otoczeniem: współczynnik h [W/(m²K)] i temperatura, z promieniowaniem po podaniu emisyjności,
- strumień ciepła albo źródło w elemencie.

Przepływ może być ustalony albo w czasie; wartości mogą iść za tabelą czasu i wartości. Gdy ciepło wchodzi do płyty z jednej strony, wybierz tę stronę.

![Mostek cieplny w płycie balkonu](heat)

![Warunki cieplne na powierzchniach](heat-conditions) ![Strumień ciepła skupia się w mostku](heat-flux)

## Temperatury jako obciążenie {#action way temperature loads heat}
W przypadku obciążenia rodzaju temperatura włącz temperatury z przepływu ciepła, ustalone albo w wybranej godzinie. Konstrukcja wydłuża się wtedy o $\alpha \Delta T$, a siły powstają tam, gdzie nie może się ruszyć.

## Woda w gruncie {#seep way water}
Wybierz {Analiza → Rodzaj analizy → Filtracja wody w gruncie} dla brył albo płyt z gruntu. Warunki:

- stojąca woda o podanym zwierciadle,
- powierzchnia, którą woda może wypływać,
- dopływ.

![Filtracja przez zaporę ziemną](seep)

Przy włączonym {Program szuka zwierciadła wody} program sam znajduje swobodne zwierciadło. Wynikami są wysokość hydrauliczna, ciśnienie, prędkość i spadek; dla każdego warunku podany jest łączny przepływ. Współczynnik filtracji pochodzi z rodzaju gruntu jako typowy, z ostrzeżeniem, więc wpisz wartość z badań.

![Poziomy wody jako warunki](seep-conditions) ![Prędkość filtracji](seep-velocity)

## Ciśnienie wody jako obciążenie {#pore way loads water}
W przypadku obciążenia włącz ciśnienie przesączającej się wody. Działa ono na bryły gruntu jak ciśnienie w porach, więc pokazywane naprężenia są efektywne. W etapach budowy to nie działa.

Równania są na stronie [Ciepło i woda – metoda](algo-fields).

=== slope | Stateczność zboczy | skarpa zbocze nasyp współczynnik bezpieczeństwa bishop redukcja wytrzymałości gwoździe geosiatka kotwa wykop ściana
> Współczynnik stateczności pionowego przekroju gruntu – z elementów skończonych i metodą Bishopa, z wodą i zbrojeniem.

![Powierzchnia poślizgu skarpy z gwoździami](slope)

## Obliczenie zbocza {#run way slope}
Włącz dodatek {Stateczność zboczy} i wybierz {Analiza → Rodzaj analizy → Stateczność zbocza}.

1. Narysuj przekrój na płaszczyźnie pionowej, osobna płyta dla każdej warstwy gruntu.
2. Podaj φ, c i γ gruntów; grunt bez odpływu wody dostaje zamiast nich cᵤ.
3. Jeśli jest woda, narysuj zwierciadło przez {Rysowanie → Woda}.
4. Ustaw obciążenia na krawędziach.
5. Wybierz obciążenie analizy i kliknij {Oblicz}.

Wynikiem jest FS – ile razy może spaść wytrzymałość, zanim zbocze się zsunie – kształt osuwiska oraz najgorszy okrąg Bishopa jako fioletowa linia. Gdy obie metody różnią się o więcej niż 10 %, program o tym mówi.

![Przekrój skarpy: grunty, zwierciadło wody i gwoździe](slope-section)

## Zbrojenie gruntu {#ties howto slope}
Narysuj linie przez {Rysowanie → Zbrojenie gruntu} i wybierz geosyntetyk, gwóźdź albo kotwę. Podaj wytrzymałość obliczeniową i opór na wyrywanie. Tych wytrzymałości program nie dzieli przez FS.

![Paleta gwoździa](tie-panel)

## Sprawdzenie według Eurokodu 7 {#ec7 howto slope codes}
{Sprawdź warunek PN-EN 1997-1 (Eurokod 7)} powtarza obliczenia z wartościami obliczeniowymi: podejście 3, wybrane w polskim załączniku krajowym. Warunek jest spełniony, gdy współczynnik wynosi co najmniej 1.

## Gdzie kończy się metoda {#limits limit slope}
Tylko płaski przekrój z płyt, bez prętów i brył. Wartości φ i c z PN-81/B-03020 nadają się do wstępnej oceny; projekt wymaga badań. Metodę opisuje strona [Zbocza – metoda](algo-slope).

=== results | Wyniki | pokaż wynik mapa wykres wartość odczyt ekstremum skala legenda obwiednia tabela
> Wybór przypadku i wielkości, odczyt dokładnych wartości i skala kolorów.

![Mapa momentów w płycie](fem-map)

## Pokazanie wyniku {#show howto results}
W trybie {Wyniki} wybierz dwie rzeczy: wynik ({Wyniki dla} – przypadek, kombinacja, obwiednia, postać albo etap) i wielkość ({Wielkość}). Na liście są tylko wielkości, które wynik naprawdę zawiera. Największa i najmniejsza wartość są zaznaczone na widoku.

Mapy są rysowane na płytach i bryłach, wykresy na prętach. Wszystkie wielkości wymienia strona [Wielkości](quantities).

![Przemieszczenie pionowe na płaskim rysunku](slab-uz)

## Znaki {#signs concept results}
- Siła osiowa i naprężenie: plus oznacza rozciąganie.
- Momenty płyt mx, my: indeks to kierunek, w którym moment rozciąga włókna – mx odpowiada prętom wzdłuż x. Plus rozciąga stronę przeciwną do osi z, czyli dół stropu.
- Wykresy momentów w prętach są rysowane po stronie rozciąganej.
- Przemieszczenie uz: minus oznacza w dół.

![Znak momentu i strona wykresu](svg:signs)

## Odczyt wartości w dowolnym punkcie {#probe howto results}
Wybierz {Odczyt wartości} (narzędzie {Odczyt}). Plakietka podąża za kursorem i pokazuje wartość w tym miejscu elementu, wykresu albo przekroju; kliknięcie ją zostawia. W palecie wybierz, co plakietki zawierają, na przykład inne wielkości, współrzędne albo tylko węzły siatki. {Pomiar odległości} mierzy odległość dwóch punktów.

![Odczyty zostawione kliknięciem](probe)

## Skala kolorów {#scale howto results colours}
Przeciągnij suwaki przy legendzie, żeby zawęzić zakres; wartości poza nim stają się szare, a znacznik największej wartości przechodzi na największą w zakresie. Od razu widać, gdzie moment przekracza wybraną liczbę. W domyślnym zestawie kolorów biel zawsze oznacza zero.

![Skala zawężona do wybranego zakresu](scale) ![Dwa zestawy kolorów](colours)

## Deformacja i animacja {#deform howto results}
{Deformacja} rysuje przemieszczony kształt; skalę dobiera program albo wpisujesz ją sam. {Animacja} przechodzi od zera do pełnego obciążenia; w przepływie ciepła biegnie przez czas, a w filtracji pokazuje wodę płynącą swoimi drogami. W modelach nieliniowych animacja tylko skaluje stan końcowy.

![Strop narysowany z ugięciem](slab-deformed)

=== result-views | Przekroje, powierzchnie i kilka okien | przekrój płaszczyzna cięcie zakres widoku powierzchnia wartości obok siebie okna wysokość wykresów
> Sposoby zajrzenia do środka modelu i porównania wyników.

## Przecięcie modelu płaszczyzną {#section howto results}
Otwórz {Zakres widoku…}. Wybierz płaszczyznę w poprzek X, Y albo Z lub box i przeciągaj ją uchwytem na widoku; kliknięcie współrzędnej pozwala ją wpisać. {Wskaż punkt} prowadzi płaszczyznę przez punkt modelu.

![Momenty w płaszczyźnie przekroju](fem-section)

Przy włączonych {Wyniki w przekroju} płyty pokazują wykres w miejscu przecięcia, a bryły mapę. Wyłączone {Ukryj odciętą część} zostawia cały model.

![Naprężenia na przecięciu brył](solid-section)

## Momenty jako powierzchnia {#relief howto results plate}
{Widok powierzchni} pokazuje wielkość płyt jak wykres pręta rozciągnięty nad stropem: płyta to zero, momenty podporowe wznoszą się nad nią, a przęsłowe wiszą pod nią – zawsze po stronie rozciąganej.

![Momenty jako powierzchnia](fem-relief)

## Wysokość wykresów {#height howto results}
Suwak {Wykresy} na dole zmienia wysokość wszystkich wykresów prętów; podwójne kliknięcie ustawia automatyczną.

![Wykres momentów zginających w ramie](fem-diagram)

## Kilka widoków naraz {#windows howto results view3d}
{Widok → Nowe okno widoku} otwiera kolejne okno tych samych obliczeń. Każde ma własny tryb, wielkość, kombinację i ukryte części, na przykład momenty obok zbrojenia. Przekrój może być wspólny, obrót także, jeśli chcesz. {Widok → Ułóż okna widoku obok siebie} układa je na ekranie.

![Dwa widoki tego samego stropu](views)

=== reactions | Reakcje | reakcja podpora siła na fundament wypadkowa tabela
> Siły, którymi podpory działają na konstrukcję: dla każdej podpory, wzdłuż linii, na powierzchniach i w każdym węźle.

![Reakcje ścian i słupów](fem-reactions)

## Pokazanie reakcji {#show howto reaction results}
W {Wielkość} wybierz jedną składową, na przykład {Reakcje podpór – siła Rz}, albo wszystkie. Punkty mają strzałki, linie wykres w kN/m, powierzchnie mapę w kN/m², a każda podpora swoją wypadkową.

{Reakcje w węzłach} pokazuje zamiast tego strzałkę z wartością w każdym podpartym węźle.

![Reakcje jako strzałki w węzłach](reaction-nodes)

## Tabela podpór {#table where reaction results}
Paleta wypisuje podpory ze wszystkimi sześcioma składowymi i sumami; kliknięcie pokazuje podporę na modelu. Sumami sprawdzisz całe obciążenie. W obwiedni tabela podaje też kombinację i pozostałe siły działające razem z największą – tak jak potrzeba do fundamentu.

![Tabela reakcji podpór](reaction-table)

## Znaki {#signs concept reaction}
Reakcje to siły podpory działające na konstrukcję w osiach globalnych, więc dodatnie Rz pcha w górę. Obciążenie fundamentu ma znak przeciwny. Momenty linii i powierzchni są liczone względem ich środka.
