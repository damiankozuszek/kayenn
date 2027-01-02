=== algo-overview | Od modelu do wyniku | przebieg obliczeń jak to działa kroki rozwiązanie układu równań założenia liniowe
> Rozdział przedstawia kolejność obliczeń, przyjęte założenia oraz sposób rozwiązania układu równań metody elementów skończonych.

## Kroki obliczeń {#steps algo analysis results}
Każde obliczenie przebiega w tej samej kolejności, niezależnie od rodzaju analizy.

1. **Złożenie modelu.** Elementy, podpory i obciążenia są zamieniane na obiekty geometryczne z własnościami. Obciążenia okładzin przechodzą na pręty, a obciążenia pobrane z projektu oraz z symulacji wiatru lub śniegu są nakładane na odpowiednie powierzchnie.
2. **Utworzenie siatki.** Powstaje jedna siatka dla prętów, płyt i brył. Stykające się części mają wspólne węzły ([Generator siatki](algo-mesh)).
3. **Agregacja.** Macierz sztywności konstrukcji jest sumą macierzy [elementów](algo-elements) przetransformowanych do osi globalnych.
4. **Rozwiązanie.** W modelu liniowym jeden rozkład macierzy służy wszystkim przypadkom obciążeń; w modelu nieliniowym równowagi szuka się krok po kroku ([Obliczenia nieliniowe](algo-nonlinear)).
5. **Wyznaczenie sił.** Siły wewnętrzne i naprężenia wynikają z przemieszczeń, a reakcje z równowagi podpartych węzłów ([Siły, wykresy i reakcje](algo-forces)).
6. **Kombinacje i obwiednie.** W modelu liniowym powstają przez superpozycję przypadków obciążeń ([Kombinacje i obwiednie](algo-combinations)).

![Wynik policzony na siatce: mapa razem z elementami](mesh-results)

## Równania podstawowe {#theory algo analysis}
Podstawą metody jest zasada prac wirtualnych [@bathe]. Dla każdego przemieszczenia wirtualnego $\delta \mathbf{u}$ zgodnego z podporami praca naprężeń jest równa pracy obciążeń:
$$\int_V \delta \mathbf{\varepsilon}^T \mathbf{\sigma} dV = \int_V \delta \mathbf{u}^T \mathbf{b} dV + \int_S \delta \mathbf{u}^T \mathbf{t} dS$$ {virtual}
gdzie $\mathbf{b}$ oznacza siły masowe, a $\mathbf{t}$ obciążenia powierzchniowe. Wewnątrz elementu przemieszczenia są interpolowane z wartości węzłowych, $\mathbf{u} = \mathbf{N} \mathbf{d}$, stąd odkształcenia $\mathbf{\varepsilon} = \mathbf{B} \mathbf{d}$, a w materiale liniowo sprężystym $\mathbf{\sigma} = \mathbf{D} \mathbf{\varepsilon}$. Po podstawieniu do (@virtual) otrzymuje się macierz i wektor obciążeń elementu
$$\mathbf{K}_e = \int_{V_e} \mathbf{B}^T \mathbf{D} \mathbf{B} dV, \quad \mathbf{F}_e = \int_{V_e} \mathbf{N}^T \mathbf{b} dV + \int_{S_e} \mathbf{N}^T \mathbf{t} dS$$ {ke}
a po agregacji układ równań konstrukcji
$$\mathbf{K} \mathbf{u} = \mathbf{F}$$ {kuf}

## Podstawowe założenia {#assumptions algo analysis}
^ Założenia analizy liniowej i sposoby odejścia od nich
| Założenie | Odstępstwo |
| --- | --- |
| materiał jest izotropowy i liniowo sprężysty | uplastycznienie, zarysowanie betonu ([Obliczenia nieliniowe](algo-nonlinear), [Zarysowanie](algo-cracking)) |
| przemieszczenia są małe, a równowagę zapisuje się na konstrukcji nieodkształconej | [duże przemieszczenia](algo-large) |
| stykające się części są połączone sztywno | przeguby, [kontakt i poślizg](algo-contact-bond) |
| cała konstrukcja istnieje od początku | [etapy budowy](algo-stages) |
| obciążenia działają statycznie | wyznaczane są tylko częstotliwości drgań własnych, bez odpowiedzi dynamicznej |

Obliczenia prowadzi się w metrach, kiloniutonach i kilopaskalach. Osie globalne tworzą układ prawoskrętny z osią Z skierowaną do góry. Węzeł prętów i płyt ma sześć stopni swobody (trzy przemieszczenia i trzy obroty), a węzeł należący wyłącznie do brył – trzy.

## Rozwiązanie układu równań {#solver algo analysis}
Macierz $\mathbf{K}$ jest rzadka, symetryczna i dodatnio określona, dlatego stosuje się rozkład Cholesky'ego
$$\mathbf{K} = \mathbf{L} \mathbf{L}^T, \quad \mathbf{L} \mathbf{y} = \mathbf{F}, \quad \mathbf{L}^T \mathbf{u} = \mathbf{y}$$ {chol}
Koszt rozkładu zależy od kolejności eliminacji niewiadomych. Kolejność tę wyznacza podział zagnieżdżony [@george]: model jest dzielony wąskimi separatorami na części zbliżonej wielkości, a niewiadome separatorów eliminuje się na końcu. W mniejszych modelach wyznacza się także kolejność metodą minimalnego stopnia i stosuje lepszą z dwóch.

Rozkład numeryczny przebiega metodą wielofrontalną [@duff]. Niezależne gałęzie drzewa eliminacji są przetwarzane równocześnie na wszystkich rdzeniach, a gęste bloki w pobliżu korzenia dzielone na kafle. W obliczeniach nieliniowych ponownie rozkłada się tylko te bloki, w których zmieniła się sztywność elementów. Po wykonaniu rozkładu każdy następny przypadek obciążenia wymaga jedynie dwóch rozwiązań układów trójkątnych (@chol).

## Mechanizmy i słaba stabilizacja {#mechanism algo limit analysis}
Zerowy element główny w rozkładzie oznacza, że część konstrukcji może się przemieszczać bez oporu. Obliczenia zostają wtedy przerwane z komunikatem o mechanizmie.

Odrębnym przypadkiem są obroty, którym żaden element nie nadaje sztywności, na przykład skręcanie pręta mającego wspólne węzły wyłącznie z bryłami. Otrzymują one sprężynę o sztywności $10^{-9}$ największej sztywności obrotowej w modelu. Wpływ na wyniki jest znacznie mniejszy od dokładności ich zapisu.

=== algo-mesh | Generator siatki | tworzenie siatki delaunay triangulacja czworokąty czworościany metoda algorytm
> Rozdział opisuje tworzenie jednej zgodnej siatki dla prętów, płyt i brył, które stykają się i przecinają w dowolny sposób.

## Wymagania {#scope concept mesh}
Siatka ma spełniać trzy warunki: (1) zgodność – stykające się części mają wspólne węzły; (2) stopniowanie – rozmiar elementów odpowiada wartościom zadanym i zmienia się łagodnie; (3) kształt – elementy są możliwie bliskie kwadratom, trójkątom równobocznym i czworościanom foremnym. Generator jest częścią programu, napisaną w języku Rust. Znaki predykatów geometrycznych (orientacja, położenie względem okręgu i sfery) wyznacza się z dokładnością adaptacyjną [@shewchuk], dzięki czemu błędy zaokrągleń nie naruszają topologii siatki.

^ Etapy tworzenia siatki
| Etap | Działanie |
| --- | --- |
| 1 | pogrupowanie płyt, obszarów obciążeń, podpór i otworów według płaszczyzn |
| 2 | przecięcie płaszczyzn, linii i punktów; podział wszystkich linii w miejscach przecięć |
| 3 | wyznaczenie pola rozmiarów |
| 4 | podział linii, wspólny dla wszystkich części, które je zawierają |
| 5 | triangulacja płaszczyzn, łączenie trójkątów w czworokąty, wygładzanie |
| 6 | czworościany w bryłach |
| 7 | przypisanie elementów do części modelu, węzły w środkach krawędzi brył |

## Połączenie geometrii {#conform algo mesh}
Płyty leżące w jednej płaszczyźnie tworzą jeden obszar triangulacji. Następnie wyznacza się wszystkie przecięcia: płyt leżących w różnych płaszczyznach, linii z liniami i płaszczyznami oraz punktów z liniami i płaszczyznami. Każda linia jest dzielona w miejscach przecięć, a powstałe odcinki są wspólne dla wszystkiego, co na nich leży. Stykające się elementy łączą się więc bez ręcznego dzielenia. Punkty odległe o mniej niż tolerancja łączenia są scalane.

![Ściana i strop dzielą węzły na wspólnej krawędzi](svg:mesh-conform)

Powierzchnie zakrzywione zastępuje się trójkątami o węzłach leżących na powierzchni; przy dużej krzywiźnie ich rozmiar jest mniejszy.

## Rozmiar elementów {#size algo mesh}
Rozmiar $s$ w punkcie $\mathbf{x}$ jest najmniejszą z wartości wymaganych przez wszystkie źródła $i$:
$$s(\mathbf{x}) = \min \left( h, \min_i ( s_i + g d_i(\mathbf{x}) ) \right), \quad g = 0,3$$ {size}
gdzie $h$ oznacza rozmiar zadany dla modelu lub płyty, $d_i$ odległość od źródła, a $g$ współczynnik wzrostu. Źródłami są zagęszczenia zadane przez użytkownika (punkty, linie, obszary) oraz lokalne wymiary geometrii, czyli odległości między krawędziami, które się nie stykają, np. szerokość wąskiego pasma.

Linię o długości $L$ dzieli się na liczbę odcinków najbliższą wartości
$$n = \int_0^L \frac{dl}{s(l)}$$ {division}
tak, aby na każdy odcinek przypadała równa część całki. Długości sąsiednich odcinków zmieniają się dzięki temu stopniowo, a podział jest taki sam dla każdej płyty i każdego pręta zawierającego tę linię.

## Płyty {#plates algo mesh plate}
Obszary płaskie są triangulowane równolegle. Węzły brzegowe łączy się przyrostową metodą Delaunaya [@bowyer; @watson], po czym odtwarza się brakujące krawędzie przez zamianę przekątnych [@sloan]. Węzły wewnętrzne rozmieszcza metoda frontalna Delaunaya [@rebay]: nowy węzeł tworzy z krawędzią frontu trójkąt o wymaganym kształcie i rozmiarze. Jeżeli siatka ma być czworokątna, powstają trójkąty prostokątne równoramienne, ustawione zgodnie z najbliższymi krawędziami, tak aby dwa z nich tworzyły kwadrat.

Pary trójkątów łączy się w kolejności jakości powstających czworokątów. Trójkąty, dla których nie ma dobrego sąsiada, pozostają. Na końcu węzły są wygładzane; przesunięcie węzła jest przyjmowane tylko wtedy, gdy poprawia najgorszy element w jego otoczeniu.

## Bryły {#solids algo mesh solid}
Powierzchnia bryły otrzymuje siatkę trójkątów tworzoną tak jak w płytach. Wnętrze jest wypełniane w następujących krokach:

1. tetraedryzacja Delaunaya węzłów powierzchni oraz węzłów prętów leżących wewnątrz,
2. odtworzenie brakujących krawędzi i ścian brzegu za pomocą dodatkowych punktów (Steinera),
3. przypisanie obszarów do brył, które je zawierają,
4. wstawianie węzłów do chwili, gdy promień kuli opisanej na każdym czworościanie jest zgodny z polem rozmiarów,
5. poprawa czworościanów o złym kształcie przez przesuwanie węzłów oraz zamianę dwóch czworościanów na trzy i trzech na dwa.

Pręty leżące wewnątrz bryły są krawędziami czworościanów, mają więc z nią wspólne węzły. Każdy czworościan otrzymuje dodatkowe węzły w środkach krawędzi (element TET10).

## Wpływ siatki na wyniki {#accuracy limit mesh results}
Przemieszczenia i momenty przęsłowe szybko się stabilizują wraz z zagęszczaniem siatki. Nad podporami punktowymi, pod siłami skupionymi i w narożach wklęsłych wartości teoretyczne są nieskończone; ekstrema rosną tam bez ograniczeń przy zmniejszaniu rozmiaru, a pokazana wartość zależy od siatki. Znaczenie inżynierskie ma w takich miejscach średnia na skończonej szerokości, suma sił albo wynik w odległości zbliżonej do grubości płyty. Praktyczną kontrolą jest powtórzenie obliczeń z rozmiarem o połowę mniejszym: zmiana nieprzekraczająca kilku procent wskazuje na wystarczającą siatkę.

=== algo-elements | Elementy skończone | belka timoszenko powłoka mitc4 dkt czworościan tet10 sformułowanie sztywność
> Rozdział podaje sformułowania elementów prętowych, płytowych i bryłowych oraz wynikające z nich właściwości rozwiązania.

![Elementy skończone programu i ich węzły](svg:elements)

## Pręty {#beam algo bar}
Pręt jest prostym elementem dwuwęzłowym o sześciu stopniach swobody w węźle. Przenosi siłę osiową, zginanie w dwóch płaszczyznach z uwzględnieniem odkształceń postaciowych (teoria Timoszenki) oraz skręcanie swobodne. W płaszczyźnie zginania współczynniki macierzy sztywności wynoszą
$$k_{ww} = \frac{12 E I}{(1 + \Phi) L^3}, \quad k_{w\varphi} = \frac{6 E I}{(1 + \Phi) L^2}, \quad k_{\varphi\varphi} = \frac{(4 + \Phi) E I}{(1 + \Phi) L}, \quad k_{\varphi\varphi}' = \frac{(2 - \Phi) E I}{(1 + \Phi) L}$$ {beam}
gdzie $k_{\varphi\varphi}$ dotyczy końca obracanego, a $k_{\varphi\varphi}'$ – przeciwległego. Wpływ ścinania opisuje parametr bezwymiarowy
$$\Phi = \frac{12 E I}{G A_s L^2}$$ {phi}
Dla $\Phi = 0$ otrzymuje się macierz belki Bernoulliego–Eulera. Macierz jest dokładna dla obciążeń w węzłach; dokładne są również siły zastępcze obciążeń rozłożonych, dlatego podział pręta na elementy nie zmienia wyniku obliczeń liniowych.

^ Pola przekroju czynne przy ścinaniu $A_s$
| Przekrój | $A_s$ |
| --- | --- |
| prostokąt | 5/6 pola |
| koło pełne | 0,9 pola |
| rura okrągła cienkościenna | połowa pola |
| dwuteownik, w kierunku środnika | wysokość × grubość środnika |
| rura prostokątna | pole ścianek równoległych do siły |

*Przykład.* Belka betonowa 0,30 × 0,50 m, $L$ = 4 m, $E$ = 33 GPa, $\nu$ = 0,2, obciążona $q$ = 20 kN/m. Ugięcie od zginania wynosi $5 q L^4 / (384 E I) = 0,647$ mm, a od ścinania $q L^2 / (8 G A_s) = 0,023$ mm. Program podaje sumę, czyli 0,670 mm – o 3,6 % więcej niż tablice pomijające ścinanie. W belkach krótszych różnica rośnie proporcjonalnie do $(h/L)^2$.

Pręt na mimośrodzie jest połączony z węzłem sztywnym ramieniem $\mathbf{e}$; przemieszczenie osi wynosi $\mathbf{u}_a = \mathbf{u} + \mathbf{\varphi} \times \mathbf{e}$. W ten sposób modeluje się współpracę żebra z płytą: siła osiowa w żebrze i siły membranowe w płycie powstają bez przyjmowania szerokości współpracującej. Skręcanie jest swobodne (Saint-Venanta); spaczenia i bimomentu nie analizuje się.

## Płyty {#shell algo plate}
Płaski element powłokowy łączy zginanie ze stanem membranowym.

^ Elementy płytowe
| Element | Zginanie | Stan membranowy |
| --- | --- | --- |
| czworokąt | MITC4, z odkształceniami postaciowymi [@dvorkin] | biliniowy z postaciami niezgodnymi, QM6 [@taylor], oraz obrót wokół normalnej |
| trójkąt | DKT, płyta cienka [@batoz] | z obrotami w węzłach [@allman] |

**Czworokąt.** Przemieszczenia i obroty są interpolowane niezależnie (teoria Mindlina–Reissnera). Gdyby odkształcenia postaciowe wyznaczać wprost z interpolacji, płyty cienkie byłyby wielokrotnie za sztywne (blokada ścinania). Dlatego pobiera się je w środkach krawędzi A, B, C, D i interpoluje liniowo:
$$\gamma_{\xi z} = \frac{1 + \eta}{2} \gamma_{\xi z}^A + \frac{1 - \eta}{2} \gamma_{\xi z}^C, \quad \gamma_{\eta z} = \frac{1 + \xi}{2} \gamma_{\eta z}^D + \frac{1 - \xi}{2} \gamma_{\eta z}^B$$ {mitc}
Postacie niezgodne umożliwiają elementowi zginanie we własnej płaszczyźnie, co jest istotne w ścianach i tarczach.

**Trójkąt.** Dyskretny warunek Kirchhoffa wymaga, aby normalna pozostawała prostopadła do powierzchni ugiętej w narożach i wzdłuż krawędzi; odkształcenia postaciowe nie są uwzględniane. W siatce złożonej głównie z czworokątów trójkąty wypełniają miejsca, w których czworokąt miałby zły kształt.

Siły przekrojowe w elemencie wynoszą
$$\mathbf{m} = \frac{E t^3}{12 (1 - \nu^2)} \mathbf{H} \mathbf{\kappa}, \quad \mathbf{n} = \frac{E t}{1 - \nu^2} \mathbf{H} \mathbf{\varepsilon}, \quad \mathbf{q} = \frac{5}{6} G t \mathbf{\gamma}$$ {plate}
gdzie $\mathbf{H}$ jest macierzą płaskiego stanu naprężenia zależną od $\nu$. W płycie grubej podpartej swobodnie moment skręcający zanika w warstwie brzegowej o szerokości zbliżonej do grubości; przy $t/a$ = 1/20 ugięcie jest wtedy o około 5 % większe niż według teorii płyt cienkich. Jest to właściwość teorii, a nie błąd.

## Bryły {#solid algo solid}
Bryły dzieli się na czworościany dziesięciowęzłowe o przemieszczeniach drugiego stopnia i – przy prostych krawędziach – odkształceniach liniowych. Macierz jest całkowana w czterech punktach o współrzędnych barycentrycznych 0,5854 i 0,1382. Element odtwarza zginanie przy jednej warstwie elementów na grubości i nie ulega blokadzie przy typowych współczynnikach Poissona. Naprężenia wyznacza się w punktach całkowania, ekstrapoluje do węzłów i uśrednia między elementami z tego samego materiału.

Pręty mające wspólne węzły z bryłami przekazują na nie wyłącznie siły, ponieważ węzły brył nie mają obrotów. Aby utwierdzić pręt w bryle, trzeba go do niej wprowadzić na pewnej długości.

## Obciążenia {#loads algo loads}
Obciążenie działające na część płyty nie musi pokrywać się z krawędziami siatki. Wielokąt obciążenia jest przycinany każdym elementem, a siły węzłowe są dokładnymi całkami po części wspólnej $S_c$:
$$F_i = \int_{S_c} N_i(x, y) p(x, y) dS$$ {clip}
Wypadkowa i moment obciążenia są zatem zachowane niezależnie od siatki. Punkty przyłożenia sił skupionych i podpory punktowe stają się węzłami siatki.

=== algo-forces | Siły, wykresy i reakcje | siły wewnętrzne uśrednianie wygładzanie żebro pręt z płytą reakcje węzły wykres
> Rozdział wyjaśnia, w jaki sposób z przemieszczeń węzłów wyznacza się siły wewnętrzne, naprężenia i reakcje, w tym siły w prętach połączonych z płytami.

## Umowa znaków {#signs ref results}
Siła osiowa jest dodatnia przy rozciąganiu. Momenty zginające w prętach rysuje się po stronie rozciąganej. Momenty $m_x$ i $m_y$ w płytach oznacza się kierunkiem zbrojenia, które je przenosi: $m_x$ zgina pasmo biegnące wzdłuż osi lokalnej x, a wartości dodatnie odpowiadają rozciąganiu powierzchni przeciwnej do zwrotu osi lokalnej z. Naprężenia w bryłach są dodatnie przy rozciąganiu. Reakcje są siłami, którymi podpora działa na konstrukcję, w osiach globalnych.

## Pręty {#bars algo bar results}
Siły na końcach wynikają z macierzy sztywności elementu i z jego obciążeń, $\mathbf{f} = \mathbf{k} \mathbf{d} - \mathbf{f}_0$. Między końcami siły wyznacza się z równowagi:
$$V(s) = V_1 - \int_0^s q dt, \quad M(s) = M_1 + V_1 s - \int_0^s q (s - t) dt$$ {along}
dlatego paraboliczny wykres momentów jest dokładny także w pręcie złożonym z jednego elementu.

## Pręty połączone z płytami {#tied algo bar plate results}
Płyta przekazuje oddziaływanie na żebro tylko w węzłach siatki. Bezpośrednie użycie sił na końcach elementów dałoby wykres ze skokiem w każdym węźle, podczas gdy w rzeczywistej konstrukcji oddziaływanie jest ciągłe. Program wyznacza więc obciążenie liniowe $t(s)$, zmienne liniowo między węzłami, którego siły zastępcze są równe siłom znalezionym w siatce:
$$\int N_i(s) t(s) ds = F_i$$ {tied}
Dla każdego ciągłego odcinka prętów jest to układ równań o macierzy trójprzekątniowej. Siły wewnętrzne wynikają z równowagi pręta pod obciążeniem $t(s)$ zgodnie z (@along). Postępowanie nie zawiera uśredniania: wypadkowe sił i momentów są zachowane. Skoki pozostają tam, gdzie mają przyczynę fizyczną, czyli przy podporach punktowych, siłach skupionych, końcach podpór liniowych i połączeniach z innymi prętami. Tak samo traktuje się pręty osadzone w bryłach z poślizgiem.

![Siła poprzeczna w żebrze przed rozłożeniem i po nim](svg:tied)

*Sprawdzenie.* W swobodnie podpartej belce teowej pod obciążeniem równomiernym $q$ siła poprzeczna na podporze jest równa dokładnie $qL/2$, także przy rzadkiej siatce.

## Płyty {#plates algo plate results}
Momenty i siły wyznacza się w każdym elemencie w jego osiach lokalnych, a następnie uśrednia w węzłach między elementami jednej płaszczyzny. Tam, gdzie zmienia się grubość, płaszczyzna lub materiał, każda strona zachowuje własną wartość. Znaczniki ekstremów pokazują wartości węzłowe – te same, z których powstaje mapa, przekrój i odczyt w punkcie.

Siły poprzeczne pochodzą z elementów uwzględniających odkształcenia postaciowe. W pobliżu ostrych naroży i podpór punktowych rosną wraz z zagęszczaniem siatki, zgodnie z teorią; w wymiarowaniu zbrojenia stosuje się dlatego [średnią na pewnej szerokości](algo-rc-punching#shear).

## Wartości główne i zastępcze {#principal algo results plate solid}
Momenty główne i ich kierunek określają zależności
$$m_{1,2} = \frac{m_x + m_y}{2} \pm \sqrt{\left(\frac{m_x - m_y}{2}\right)^2 + m_{xy}^2}, \quad \tan 2\theta = \frac{2 m_{xy}}{m_x - m_y}$$ {principal}
Naprężenie zastępcze według hipotezy Hubera–Misesa wynosi
$$\sigma_{eq} = \sqrt{\frac{(\sigma_1 - \sigma_2)^2 + (\sigma_2 - \sigma_3)^2 + (\sigma_3 - \sigma_1)^2}{2}}$$ {eq}
Jest przeznaczone dla metali. W betonie i gruncie należy oceniać naprężenia główne.

## Naprężenia w prętach {#stress algo bar results}
$$\sigma = \frac{N}{A} + \frac{M_y}{I_y} z + \frac{M_z}{I_z} y$$ {sigma}
Pokazywana jest wartość o największej wartości bezwzględnej na krawędzi przekroju. Skręcania i ścinania nie uwzględnia się. Dla przekroju określonego wyłącznie charakterystykami liczbowymi, bez wymiarów, wyznacza się tylko iloraz $N/A$.

## Reakcje {#reactions algo reaction results}
Reakcja w podpartym węźle jest siłą brakującą do jego równowagi, $\mathbf{R} = \mathbf{K} \mathbf{u} - \mathbf{F}$. Jeżeli węzeł należy do kilku podpór, reakcję przypisuje się podporom, które unieruchamiają go sztywno: najpierw punktowej, następnie liniowym i powierzchniowym proporcjonalnie do odpowiadającej im długości lub pola. Między podpory sprężyste dzieli się ją proporcjonalnie do sztywności. Suma po podporach jest zawsze równa sumie po węzłach, a ta równoważy obciążenie; obie sumy są podawane z wynikami i stanowią podstawową kontrolę obliczeń.

Przebieg reakcji wzdłuż linii [kN/m] lub na powierzchni [kN/m²] wyznacza się z wartości węzłowych tak samo jak obciążenie $t(s)$ w (@tied).

=== algo-combinations | Kombinacje i obwiednie | współczynnik częściowy psi 6.10a 6.10b 6.14b gamma tablica obwiednia metoda pn-en 1990
> Rozdział podaje zasady tworzenia kombinacji oddziaływań według PN-EN 1990 z Załącznikiem krajowym oraz sposób wyznaczania obwiedni.

## Zakres i oznaczenia {#scope ref combo}
Przypadki obciążeń zawierają wartości charakterystyczne. Wartości obliczeniowe powstają dopiero w kombinacjach.

^ Oznaczenia
| Symbol | Znaczenie |
| --- | --- |
| $G_{k,j}$ | wartość charakterystyczna oddziaływania stałego j |
| $Q_{k,1}$, $Q_{k,i}$ | wiodące oddziaływanie zmienne i oddziaływania towarzyszące |
| $A_d$ | oddziaływanie wyjątkowe |
| $\gamma_G$, $\gamma_Q$ | współczynniki częściowe |
| $\psi_0$, $\psi_1$, $\psi_2$ | współczynniki wartości kombinacyjnej, częstej i quasi-stałej |
| $\xi$ | współczynnik redukcyjny niekorzystnych oddziaływań stałych, 0,85 |

## Wyrażenia i współczynniki {#factors algo combo}
W stanie granicznym nośności STR stosuje się mniej korzystne z dwóch wyrażeń [@ec0]:
$$\sum_j \gamma_{G,j} G_{k,j} + \gamma_{Q,1} \psi_{0,1} Q_{k,1} + \sum_{i>1} \gamma_{Q,i} \psi_{0,i} Q_{k,i}$$ {a610}
$$\sum_j \xi \gamma_{G,j} G_{k,j} + \gamma_{Q,1} Q_{k,1} + \sum_{i>1} \gamma_{Q,i} \psi_{0,i} Q_{k,i}$$ {b610}
W (@a610) każde oddziaływanie zmienne ma wartość kombinacyjną, a w (@b610) wiodące ma wartość pełną, natomiast oddziaływania stałe są zredukowane.

^ Współczynniki częściowe i wyrażenia PN-EN 1990
| Zestaw | Wyrażenie | γG niekorzystne / korzystne | γQ |
| --- | --- | --- | --- |
| STR | 6.10a i 6.10b | 1,35 / 1,0; w 6.10b ξ·γG = 1,15 | 1,5 |
| STR, prostsza zasada | 6.10 | 1,35 / 1,0 | 1,5 |
| EQU | 6.10 | 1,1 / 0,9 | 1,5 |
| GEO | 6.10, zestaw C | 1,0 / 1,0 | 1,3 |
| wyjątkowa | 6.11b | 1,0 | ψ₁ dla wiodącego, ψ₂ dla pozostałych |
| charakterystyczna | 6.14b | 1,0 | 1,0 wiodące, ψ₀ pozostałe |
| częsta | 6.15b | 1,0 | ψ₁ wiodące, ψ₂ pozostałe |
| quasi-stała | 6.16b | 1,0 | ψ₂ |

*Przykład.* Element przenosi siłę 10 kN od oddziaływań stałych, 5 kN od obciążenia użytkowego kategorii A i 2 kN od śniegu. Wyrażenie (@a610) daje $1,35 · 10 + 1,5 · 0,7 · 5 + 1,5 · 0,5 · 2 = 20,25$ kN. Wyrażenie (@b610) daje $1,15 · 10 + 1,5 · 5 + 1,5 · 0,5 · 2 = 20,50$ kN przy wiodącym obciążeniu użytkowym i 19,75 kN przy wiodącym śniegu. Wartość obliczeniowa wynosi 20,50 kN.

## Współczynniki ψ {#psi ref combo}
^ Współczynniki ψ dla budynków
| Oddziaływanie | ψ₀ | ψ₁ | ψ₂ |
| --- | --- | --- | --- |
| użytkowe A, B | 0,7 | 0,5 | 0,3 |
| użytkowe C, D | 0,7 | 0,7 | 0,6 |
| magazyny E | 1,0 | 0,9 | 0,8 |
| pojazdy F (do 30 kN) | 0,7 | 0,7 | 0,6 |
| pojazdy G | 0,7 | 0,5 | 0,3 |
| dachy H | 0 | 0 | 0 |
| śnieg do 1000 m | 0,5 | 0,2 | 0 |
| śnieg powyżej 1000 m | 0,7 | 0,5 | 0,2 |
| wiatr | 0,6 | 0,2 | 0 |
| temperatura | 0,6 | 0,5 | 0 |

## Co działa razem {#rules algo combo}
- Wszystkie przypadki stałe działają w każdej kombinacji. Przypadki jednej grupy mają wspólny współczynnik, odrębne grupy – niezależne, dlatego dla każdej z nich bada się wartość niekorzystną i korzystną.
- Obciążenia użytkowe są jednym oddziaływaniem: wszystkie są wiodące albo wszystkie towarzyszące, a każdy przypadek może nie wystąpić.
- Jednocześnie działa najwyżej jeden przypadek śniegu i jeden przypadek wiatru. Obciążenia kategorii H nie występują razem ze śniegiem ani wiatrem (PN-EN 1991-1-1, 3.3.2).
- Przypadek wyjątkowy działa najwyżej jeden, wyłącznie w kombinacjach wyjątkowych.
- Układy obciążenia użytkowego w [strefach](algo-imposed) wykluczają się wzajemnie.

Kombinacje, których wszystkie współczynniki leżą między współczynnikami innych, nie mogą być miarodajne w modelu liniowym i są pomijane. Tworzy się najwyżej 5000 kombinacji.

## Obwiednie {#envelope algo combo results}
W modelu liniowym wartość $E$ danej wielkości w miejscu $x$ w kombinacji $j$ jest sumą po przypadkach obciążeń, a obwiednię wyznacza się w każdym miejscu oddzielnie:
$$E_{max}(x) = \max_j \sum_i \gamma_{ij} E_i(x), \quad E_{min}(x) = \min_j \sum_i \gamma_{ij} E_i(x)$$ {env}
Razem z wartością zapamiętuje się miarodajną kombinację. Wynikają z tego dwa wnioski. Sąsiednie miejsca obwiedni mogą pochodzić z różnych kombinacji, dlatego obwiednia nie ma postaci odkształconej. Ekstremum jednej wielkości nie należy też zestawiać z ekstremum innej: moment i siłę osiową działające jednocześnie odczytuje się z jednej kombinacji. W wymiarowaniu zbrojenia, stali i drewna każdą kombinację bada się oddzielnie, z właściwym jej zestawem sił.

W modelu nieliniowym superpozycja nie obowiązuje; każdą kombinację oblicza się osobno, a obwiednia powstaje z tych wyników. Podobnie jest z wielkościami pochodnymi, takimi jak momenty główne i naprężenia zastępcze: wyznacza się je w każdej kombinacji przed wyborem ekstremum.

![Obwiednia momentów ramy z wszystkich kombinacji](envelope)
