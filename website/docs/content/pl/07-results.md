=== stages | Etapy budowy | fazy budowy kolejność montaż podparcie montażowe naciąg wykop dodaj usuń
> Analiza odtwarza przebieg budowy: każdy etap rozpoczyna się od stanu naprężeń i przemieszczeń pozostawionego przez poprzedni.

![Most podwieszony w jednym z etapów](stages)

## Przygotowanie etapów {#set way stages}
Należy wybrać {Analiza → Rodzaj analizy → Etapy budowy}. Pojawi się panel z listą etapów. Analiza ta jest potrzebna, gdy kolejność prac wpływa na siły: podparcia montażowe, wykopy, naciągane wanty, stropy zespolone.

1. Dodać etap i nadać mu nazwę.
2. Zaznaczyć elementy albo podpory i określ, czy w tym etapie się pojawiają, czy znikają.
3. Dla każdego przypadku podać mnożnik, z jakim działa od tego etapu.
4. W razie potrzeby wpisać naciąg cięgien i prętów. Po etapie ich długość jest ustalona, a siła zmienia się razem z konstrukcją.
5. Kliknąć {Oblicz}. W wynikach wybrać etap.

Element, który pojawia się w danym etapie, wcześniej nie istnieje. Elementy niewymienione w żadnym etapie istnieją od początku.

![Lista etapów i to, co pojawia się w wybranym](stages-panel)

![Cztery chwile budowy mostu](stages-series)

## Zasady obliczania etapów {#notes concept stages}
- Nowy element jest początkowo wolny od naprężeń. Nowe pręty i płyty są przedłużeniem odkształconej części, do której dochodzą.
- Podpora dodana później utrzymuje położenie, w którym znajduje się wtedy konstrukcja, a nie położenie pierwotne.
- {Przemieszczenia od tego etapu} liczy przemieszczenia od początku tego etapu, na przykład osiadanie po wybudowaniu ściany.
- {Pokaż tylko to, co jest w tym etapie} ukrywa pozostałe części.

## Czego etapy nie obejmują {#limits limit stages}
Nie uwzględnia się wpływu czasu: pełzania, skurczu, dojrzewania betonu ani konsolidacji gruntu. Kombinacje, zarysowanie i duże przemieszczenia nie działają w etapach. Metodę opisuje strona [Etapy budowy – metoda](algo-stages).

## Przykład: podpora montażowa {#example concept stages}
Belka o rozpiętości 6 m i ciężarze 6 kN/m jest podczas budowy podparta w środku. Następnie podporę się usuwa.

^ Momenty w środku belki
| Etap | Obliczenie | Moment |
| --- | --- | --- |
| 1, z podporą | $-g L^2 / 32$; reakcja podpory $0,625 g L$ = 22,5 kN | −6,75 kNm |
| 2, usunięcie podpory | reakcja działa w dół: $+22,5 · 6 / 4$ | +33,75 kNm |
| razem | $= g L^2 / 8$ | 27,0 kNm |

W sprężystej belce o stałym przekroju stan końcowy jest taki sam jak bez podpory, co służy jako kontrola. Inaczej jest, gdy przekrój powiększa się między etapami, np. w stropie zespolonym: obciążenie przyłożone później, w tym odwrócona reakcja podpory, przenosi wtedy większy przekrój. To uzasadnia stosowanie analizy etapów.

=== heat-water | Przepływ ciepła i woda w gruncie | ciepło temperatura mostek cieplny pożar izolacja filtracja zwierciadło wody gruntowej zapora odwodnienie
> Ten sam model służy do wyznaczania pól temperatury, ustalonych i zmiennych w czasie, oraz filtracji wody w gruncie.

## Przepływ ciepła {#heat way heat temperature}
Należy wybrać {Analiza → Rodzaj analizy → Przepływ ciepła} i nadać warunki powierzchniom, krawędziom, punktom albo elementom:

- stała temperatura,
- wymiana z otoczeniem: współczynnik h [W/(m²K)] i temperatura, z promieniowaniem po podaniu emisyjności,
- strumień ciepła albo źródło w elemencie.

Przepływ może być ustalony albo w czasie; wartości mogą zmieniać się według tabeli. Gdy ciepło dopływa do płyty z jednej strony, należy wybrać tę stronę.

![Mostek cieplny w płycie balkonu](heat)

![Warunki cieplne na powierzchniach](heat-conditions) ![Strumień ciepła skupia się w mostku](heat-flux)

## Temperatury jako obciążenie {#action way temperature loads heat}
W przypadku obciążenia rodzaju temperatura należy włączyć temperatury z przepływu ciepła, ustalone albo w wybranej godzinie. Konstrukcja wydłuża się wtedy o $\alpha \Delta T$, a siły powstają tam, gdzie wydłużenie jest skrępowane.

## Woda w gruncie {#seep way water}
Należy wybrać {Analiza → Rodzaj analizy → Filtracja wody w gruncie} dla brył albo płyt z gruntu. Warunki:

- stojąca woda o podanym zwierciadle,
- powierzchnia wypływu wody,
- dopływ.

![Filtracja przez zaporę ziemną](seep)

Przy włączonym {Program szuka zwierciadła wody} program sam znajduje swobodne zwierciadło. Wynikami są wysokość hydrauliczna, ciśnienie, prędkość i spadek; dla każdego warunku podany jest łączny przepływ. Współczynnik filtracji pochodzi z rodzaju gruntu jako typowy, z ostrzeżeniem, więc wpisać wartość z badań.

![Poziomy wody jako warunki](seep-conditions) ![Prędkość filtracji](seep-velocity)

## Ciśnienie wody jako obciążenie {#pore way loads water}
W przypadku obciążenia należy włączyć ciśnienie przesączającej się wody. Działa ono na bryły gruntu jak ciśnienie w porach, więc pokazywane naprężenia są efektywne. Opcja ta nie jest dostępna w etapach budowy.

Równania są na stronie [Ciepło i woda – metoda](algo-fields).

## Typowe wartości {#values ref heat water}
^ Współczynnik przewodzenia ciepła (PN-EN ISO 10456)
| Materiał | λ [W/(m·K)] |
| --- | --- |
| beton (wartość domyślna programu) | 2,0 |
| żelbet, 1 % stali | 2,3 |
| stal konstrukcyjna | 50 |
| drewno iglaste | 0,13 |
| szkło | 1,0 |

^ Rząd wielkości współczynnika filtracji gruntów
| Grunt | k [m/s] |
| --- | --- |
| żwir | $10^{-2}$ i więcej |
| piasek | $10^{-5}$–$10^{-2}$ |
| pył | $10^{-8}$–$10^{-5}$ |
| ił | poniżej $10^{-8}$ |

Przepuszczalność gruntów jednego rodzaju może się różnić o kilka rzędów wielkości. Przy ustalonej filtracji w gruncie jednorodnym wysokość hydrauliczna i ciśnienie w ogóle od niej nie zależą, natomiast wydatek jest do niej proporcjonalny. Wydatek należy więc obliczać tylko na podstawie wartości zmierzonych.

=== slope | Stateczność zboczy | skarpa zbocze nasyp współczynnik bezpieczeństwa bishop redukcja wytrzymałości gwoździe geosiatka kotwa wykop ściana
> Współczynnik stateczności pionowego przekroju gruntu wyznacza się metodą redukcji wytrzymałości i metodą Bishopa, z wodą gruntową i zbrojeniem.

![Powierzchnia poślizgu skarpy z gwoździami](slope)

## Obliczenie zbocza {#run way slope}
Należy włączyć dodatek {Stateczność zboczy} i wybrać {Analiza → Rodzaj analizy → Stateczność zbocza}.

1. Narysować przekrój na płaszczyźnie pionowej, osobna płyta dla każdej warstwy gruntu.
2. Podać φ, c i γ gruntów; dla gruntu w warunkach bez odpływu podaje się zamiast nich cᵤ.
3. Jeżeli występuje woda gruntowa, należy narysować zwierciadło przez {Rysowanie → Woda}.
4. Ustawić obciążenia na krawędziach.
5. Wybrać obciążenie analizy i kliknąć {Oblicz}.

Wynikiem jest FS – krotność, o jaką można zmniejszyć wytrzymałość do utraty stateczności – kształt osuwiska oraz najniekorzystniejszy okrąg Bishopa (linia fioletowa). Gdy wyniki obu metod różnią się o więcej niż 10 %, pojawia się ostrzeżenie.

![Przekrój skarpy: grunty, zwierciadło wody i gwoździe](slope-section)

## Zbrojenie gruntu {#ties howto slope}
Należy narysować linie przez {Rysowanie → Zbrojenie gruntu} i wybrać geosyntetyk, gwóźdź albo kotwę. Należy podać wytrzymałość obliczeniową i opór na wyrywanie. Tych wytrzymałości program nie dzieli przez FS.

![Paleta gwoździa](tie-panel)

## Sprawdzenie według Eurokodu 7 {#ec7 howto slope codes}
{Sprawdź warunek PN-EN 1997-1 (Eurokod 7)} powtarza obliczenia z wartościami obliczeniowymi: podejście 3, wybrane w polskim załączniku krajowym. Warunek jest spełniony, gdy współczynnik wynosi co najmniej 1.

## Granice stosowania metody {#limits limit slope}
Analiza obejmuje wyłącznie płaski przekrój z płyt, bez prętów i brył. Wartości φ i c z PN-81/B-03020 nadają się do wstępnej oceny; projekt wymaga badań. Metodę opisuje strona [Zbocza – metoda](algo-slope).

## Wymiary przekroju {#domain howto slope}
Granice przekroju nie mogą ograniczać poślizgu. Dla zbocza o wysokości $H$ zaleca się następujące odległości.

^ Zasięg przekroju gruntu
| Kierunek | Odległość |
| --- | --- |
| za koroną | co najmniej 2,5 H |
| przed podnóżem | co najmniej 1,5 H |
| poniżej podnóża | co najmniej H lub do warstwy mocnej |

Powierzchnia poślizgu na mapie powinna kończyć się wewnątrz przekroju. Jeżeli sięga boku lub spodu, przekrój należy powiększyć. Rozmiar elementów nie powinien przekraczać około H/10.

## Interpretacja współczynnika {#meaning concept slope}
Współczynnik stateczności odnosi się do wytrzymałości, a nie do obciążenia: FS = 1,3 oznacza, że zbocze uległoby zniszczeniu po podzieleniu $\tan\varphi$ i $c$ przez 1,3. Wartość bliska 1 oznacza stan równowagi granicznej. Jeżeli oblicza się warunek obliczeniowy PN-EN 1997-1, współczynniki częściowe są już uwzględnione, a wymagana wartość wynosi 1,0.

=== results | Wyniki | pokaż wynik mapa wykres wartość odczyt ekstremum skala legenda obwiednia tabela
> Strona opisuje prezentację wyników, umowy znaków, odczyt wartości i skalę map.

![Mapa momentów w płycie](fem-map)

## Pokazanie wyniku {#show howto results}
W trybie {Wyniki} wybiera się wynik ({Wyniki dla} – przypadek, kombinacja, obwiednia, postać albo etap) i wielkość ({Wielkość}). Na liście są tylko wielkości, które zawiera dany wynik. Największa i najmniejsza wartość są zaznaczone na widoku.

Mapy są rysowane na płytach i bryłach, wykresy na prętach. Wszystkie wielkości wymienia strona [Wielkości](quantities).

![Przemieszczenie pionowe na płaskim rysunku](slab-uz)

## Znaki {#signs concept results}
- Siła osiowa i naprężenie: plus oznacza rozciąganie.
- Momenty płyt mx, my: indeks to kierunek, w którym moment rozciąga włókna – mx odpowiada prętom wzdłuż x. Plus rozciąga stronę przeciwną do osi z, czyli dół stropu.
- Wykresy momentów w prętach są rysowane po stronie rozciąganej.
- Przemieszczenie uz: minus oznacza w dół.

![Znak momentu i strona wykresu](svg:signs)

## Odczyt wartości w dowolnym punkcie {#probe howto results}
Należy wybrać {Odczyt wartości} (narzędzie {Odczyt}). Plakietka podąża za kursorem i pokazuje wartość w tym miejscu elementu, wykresu albo przekroju; kliknięcie ją utrwala. W palecie ustala się zawartość plakietek, na przykład inne wielkości, współrzędne albo tylko węzły siatki. {Pomiar odległości} mierzy odległość dwóch punktów.

![Odczyty zostawione kliknięciem](probe)

## Skala kolorów {#scale howto results colours}
Należy przeciągnąć suwaki przy legendzie, aby zawęzić zakres; wartości poza nim stają się szare, a znacznik największej wartości przechodzi na największą w zakresie. Od razu widać, gdzie moment przekracza wybraną liczbę. W domyślnym zestawie kolorów biel zawsze oznacza zero.

![Skala zawężona do wybranego zakresu](scale) ![Dwa zestawy kolorów](colours)

## Deformacja i animacja {#deform howto results}
{Deformacja} rysuje przemieszczony kształt; skalę dobiera program albo podaje użytkownik. {Animacja} przechodzi od zera do pełnego obciążenia; w przepływie ciepła przedstawia przebieg w czasie, a w filtracji – ruch wody wzdłuż linii prądu. W modelach nieliniowych animacja tylko skaluje stan końcowy.

![Strop narysowany z ugięciem](slab-deformed)

## Uśrednianie w węzłach {#averaging concept results mesh}
Naprężenia i siły wewnętrzne oblicza się osobno w każdym elemencie, dlatego we wspólnym węźle sąsiednie elementy dają różne wartości. Mapa pokazuje ich średnią. Uśrednianie odbywa się tylko w obrębie jednej płyty: przy zmianie grubości, materiału lub płaszczyzny wartości pozostają rozdzielone, ponieważ skok ma tam uzasadnienie fizyczne.

Różnica wartości w sąsiednich elementach jest miarą błędu rozwiązania. Tam, gdzie jest duża, siatka jest zbyt rzadka albo miejsce jest [osobliwe](mesh#study).

## Wielkości złożone {#equivalent ref results plate solid}
Naprężenie zastępcze według hipotezy Hubera–Misesa opisuje wytężenie metali ciągliwych:
$$\sigma_{eq} = \sqrt{\frac{1}{2} ((\sigma_1 - \sigma_2)^2 + (\sigma_2 - \sigma_3)^2 + (\sigma_3 - \sigma_1)^2)}$$ {mises}
gdzie $\sigma_1$, $\sigma_2$, $\sigma_3$ są naprężeniami głównymi. Porównuje się je z granicą plastyczności. Dla betonu i gruntu nie jest właściwe; należy wtedy używać naprężeń głównych lub odpowiedniego warunku wytrzymałości. Wszystkie wielkości wymienia strona [Wielkości w wynikach](quantities).

=== result-views | Przekroje, powierzchnie i kilka okien | przekrój płaszczyzna cięcie zakres widoku powierzchnia wartości obok siebie okna wysokość wykresów
> Przekroje, wykresy powierzchniowe i dodatkowe okna pokazują rozkład wielkości wewnątrz modelu i umożliwiają porównywanie wyników.

## Przecięcie modelu płaszczyzną {#section howto results}
Należy otworzyć {Zakres widoku…}. Należy wybrać płaszczyznę w poprzek X, Y albo Z lub box i przeciągać ją uchwytem na widoku; kliknięcie współrzędnej pozwala ją wpisać. {Wskaż punkt} prowadzi płaszczyznę przez punkt modelu.

![Momenty w płaszczyźnie przekroju](fem-section)

Przy włączonych {Wyniki w przekroju} płyty pokazują wykres w miejscu przecięcia, a bryły mapę. Po wyłączeniu {Ukryj odciętą część} widoczny pozostaje cały model.

![Naprężenia na przecięciu brył](solid-section)

## Momenty jako powierzchnia {#relief howto results plate}
{Widok powierzchni} pokazuje wielkość płyt jak wykres pręta rozciągnięty nad stropem: płyta wyznacza poziom zerowy, momenty podporowe odkłada się nad nią, a przęsłowe pod nią, zawsze po stronie rozciąganej.

![Momenty jako powierzchnia](fem-relief)

## Wysokość wykresów {#height howto results}
Suwak {Wykresy} na dole zmienia wysokość wszystkich wykresów prętów; podwójne kliknięcie ustawia automatyczną.

![Wykres momentów zginających w ramie](fem-diagram)

## Kilka widoków jednocześnie {#windows howto results view3d}
{Widok → Nowe okno widoku} otwiera kolejne okno tych samych obliczeń. Każde ma własny tryb, wielkość, kombinację i ukryte części, na przykład momenty obok zbrojenia. Przekrój i obrót mogą być wspólne. {Widok → Ułóż okna widoku obok siebie} układa je na ekranie.

![Dwa widoki tego samego stropu](views)

## Formy prezentacji {#forms ref results view3d}
^ Wybór formy prezentacji
| Cel | Forma |
| --- | --- |
| położenie wartości ekstremalnych w płycie | mapa |
| przebieg wzdłuż linii, do rozmieszczenia prętów | wykres w przekroju |
| ogólna praca płyty, strefy rozciągane górą i dołem | momenty jako powierzchnia |
| naprężenie wewnątrz bryły | mapa na przekroju |
| porównanie dwóch wielkości lub kombinacji | dwa okna obok siebie |
| dokładna wartość | odczyt w punkcie |

Wszystkie formy korzystają z tych samych wartości, więc odczyt na mapie, na powierzchni i w przekroju daje w tym samym punkcie tę samą liczbę.

=== reactions | Reakcje | reakcja podpora siła na fundament wypadkowa tabela
> Siły, którymi podpory działają na konstrukcję: dla każdej podpory, wzdłuż linii, na powierzchniach i w każdym węźle.

![Reakcje ścian i słupów](fem-reactions)

## Pokazanie reakcji {#show howto reaction results}
W {Wielkość} należy wybrać jedną składową, na przykład {Reakcje podpór – siła Rz}, albo wszystkie. Punkty mają strzałki, linie wykres w kN/m, powierzchnie mapę w kN/m², a każda podpora swoją wypadkową.

{Reakcje w węzłach} pokazuje zamiast tego strzałkę z wartością w każdym podpartym węźle.

![Reakcje jako strzałki w węzłach](reaction-nodes)

## Tabela podpór {#table where reaction results}
Paleta zawiera listę podpór ze wszystkimi sześcioma składowymi i sumami; kliknięcie pokazuje podporę na modelu. Sumy umożliwiają kontrolę całego obciążenia. W obwiedni tabela podaje też kombinację i pozostałe siły działające razem z największą , co jest potrzebne do projektowania fundamentu.

![Tabela reakcji podpór](reaction-table)

## Znaki {#signs concept reaction}
Reakcje to siły podpory działające na konstrukcję w osiach globalnych, więc dodatnia Rz jest skierowana w górę. Obciążenie fundamentu ma znak przeciwny. Momenty linii i powierzchni są liczone względem ich środka.

## Wykorzystanie do projektowania fundamentów {#foundation howto reaction combo}
Dla stopy fundamentowej potrzebne są składowe działające jednocześnie, a nie wartości ekstremalne każdej z nich z osobna. W obwiedni wybiera się jedną składową, a tabela podaje kombinację, w której jest ona ekstremalna, wraz z pozostałymi siłami z tej samej kombinacji. Zwykle rozpatruje się następujące zestawy:

^ Zestawy sił do projektowania stopy
| Zestaw | Znaczenie |
| --- | --- |
| największe $R_z$ z towarzyszącymi momentami | naciski na podłoże |
| najmniejsze $R_z$ z towarzyszącymi momentami | wywrócenie, odrywanie |
| największa siła pozioma z towarzyszącym $R_z$ | przesunięcie |
| największy moment z towarzyszącym $R_z$ | mimośród |

Do osiadań stosuje się kombinacje charakterystyczne, a do nośności podłoża – kombinacje z zestawu wymaganego przez PN-EN 1997-1.
