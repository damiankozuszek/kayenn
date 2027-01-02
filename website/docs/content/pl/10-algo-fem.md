=== algo-overview | Od modelu do wyniku | przebieg obliczeń jak to działa kroki rozwiązanie układu równań założenia liniowe
> Co się dzieje między kliknięciem Oblicz a mapą na ekranie.

## Kroki obliczeń {#steps algo analysis results}
1. **Model jest sprawdzany i składany.** Elementy, podpory i obciążenia stają się warstwami z własnościami; okładziny zamieniają się w obciążenia prętów; obciążenia z projektu i symulacji trafiają na swoje powierzchnie.
2. **Powstaje siatka** – jedna dla prętów, płyt i brył, w której wszystko, co się styka, ma wspólne węzły. Zobacz [Generator siatki](algo-mesh).
3. **Składana jest macierz sztywności** z macierzy [elementów](algo-elements).
4. **Rozwiązywany jest układ równań** $\mathbf{K} \mathbf{u} = \mathbf{F}$ – w modelu liniowym raz dla wszystkich przypadków, w nieliniowym krok po kroku.
5. **Z przemieszczeń wyznaczane są siły**, a reakcje z równowagi podpartych węzłów.
6. **Kombinacje i obwiednie** powstają przez sumowanie przypadków, jeśli model jest liniowy.

![Wynik policzony na siatce: mapa razem z elementami](mesh-results)

## Podstawowe założenia {#assumptions algo analysis}
Wewnątrz obowiązują m, kN i kPa. Materiały są izotropowe i liniowo sprężyste, dopóki nie włączysz uplastycznienia albo zarysowania. Przemieszczenia są małe, dopóki nie włączysz dużych. Układ jest prawoskrętny, oś Z w górę.

## Rozwiązanie układu równań {#solver algo analysis}
Macierz jest rzadka, symetryczna i dodatnio określona, więc rozkłada się ją metodą Cholesky'ego $\mathbf{K} = \mathbf{L}\mathbf{L}^T$. Kolejność niewiadomych ustala podział zagnieżdżony, który tnie model na niezależne części; są one rozkładane równocześnie na wszystkich rdzeniach procesora (metoda wielofrontalna).

Zero na przekątnej oznacza, że coś może się swobodnie ruszać; program zgłasza mechanizm. Swobodne obroty bez żadnej sztywności, na przykład skręcanie pręta na bryłach, dostają sprężynę 10⁹ razy słabszą od najsztywniejszego obrotu, co nie zmienia wyników.

=== algo-mesh | Generator siatki | tworzenie siatki delaunay triangulacja czworokąty czworościany metoda algorytm
> Jak powstaje jedna siatka z prętów, płyt i brył, które stykają się i przecinają w dowolnych miejscach.

Generator jest częścią programu, napisaną w języku Rust.

## Połączenie geometrii {#conform algo mesh}
Płyty leżące w jednej płaszczyźnie stają się jednym obszarem. Potem program znajduje wszystkie przecięcia: płyt z różnych płaszczyzn, linii z liniami i płaszczyznami oraz punkty na liniach. W tych miejscach każda linia jest dzielona, a kawałki są wspólne dla wszystkiego, co na nich leży. Dlatego stykające się elementy łączą się bez ręcznego dzielenia.

![Ściana i strop dzielą węzły na wspólnej krawędzi](svg:mesh-conform)

## Rozmiar elementów {#size algo mesh}
Rozmiar w danym miejscu to najmniejsza wartość z: rozmiaru modelu albo płyty, pobliskich zagęszczeń i lokalnego wymiaru geometrii – odległości do najbliższej krawędzi, która się nie styka. Z dala od drobnego szczegółu elementy rosną o 0,3 odległości, więc sąsiednie mało się różnią.

## Płyty {#plates algo mesh plate}
Najpierw dzielone są krawędzie, tak samo dla każdej płyty i pręta, które na nich leżą. Wnętrze wypełnia triangulacja Delaunaya z więzami, w której każdy nowy punkt tworzy na froncie trójkąt o pożądanym kształcie (metoda frontalna Delaunaya). Pary trójkątów są potem łączone w czworokąty, od najlepszych, a węzły wygładzane tak, żeby poprawiał się najgorszy element wokół węzła. Kilka trójkątów zostaje.

## Bryły {#solids algo mesh solid}
Powierzchnia dostaje siatkę tak jak płyty. Wnętrze wypełniają czworościany metodą Bowyera–Watsona; brakujące krawędzie i ściany odtwarzają dodatkowe punkty, a złe czworościany naprawia przesuwanie węzłów i zamiana ścian. Pręty wewnątrz bryły są krawędziami czworościanów, więc mają z nią wspólne węzły. Elementy dostają też węzły w środkach krawędzi.

=== algo-elements | Elementy skończone | belka timoszenko powłoka mitc4 dkt czworościan tet10 sformułowanie sztywność
> Jakie elementy opisują pręty, płyty i bryły i co z tego wynika dla dokładności.

![Elementy skończone programu i ich węzły](svg:elements)

## Pręty {#beam algo bar}
Pręt to belka Timoszenki o dwóch węzłach i sześciu przemieszczeniach w każdym: siła osiowa, zginanie w dwóch płaszczyznach z odkształceniem od ścinania i skręcanie swobodne. Macierz sztywności jest dokładna dla obciążeń w węzłach, a siły zastępcze obciążenia rozłożonego też są dokładne; podział pręta zmienia tylko jego rysunek i połączenie z płytami.

Ponieważ ścinanie jest uwzględnione, krótkie wysokie belki uginają się trochę bardziej niż według zwykłych tablic. Pręt na mimośrodzie łączy się z węzłem sztywnym ramieniem – tak pracują żebra z płytą.

Skręcanie jest swobodne (Saint-Venanta); spaczenia program nie śledzi.

## Płyty {#shell algo plate}
Każda płyta przenosi jednocześnie zginanie i siły w swojej płaszczyźnie.

| Element | Zginanie | W płaszczyźnie |
| --- | --- | --- |
| czworokąt | MITC4 – z odkształceniem od ścinania (Mindlin) | QM6 z obrotem wokół osi z |
| trójkąt | DKT – płyta cienka (Kirchhoff) | Allman, z tym samym obrotem |

MITC4 bierze odkształcenia postaciowe ze środków krawędzi, więc cienkie płyty się nie blokują. Momenty są w elemencie liniowe.

## Bryły {#solid algo solid}
Bryły to czworościany o dziesięciu węzłach (TET10) i liniowych odkształceniach, całkowane w czterech punktach. Dobrze opisują zginanie i nie blokują się w zwykłych materiałach. Naprężenia są uśredniane w węzłach między elementami z tego samego materiału.

## Obciążenia {#loads algo loads}
Obciążenie części płyty nie wymaga krawędzi siatki: jego wielokąt jest przecinany z każdym elementem, a siły w węzłach to dokładne całki po wspólnej części. Suma sił i ich moment są więc zawsze zachowane.

=== algo-forces | Siły, wykresy i reakcje | siły wewnętrzne uśrednianie wygładzanie żebro pręt z płytą reakcje węzły wykres
> Jak siły wynikają z przemieszczeń i dlaczego wykresy żeber nie mają zębów.

## Pręty {#bars algo bar results}
Siły na końcach wynikają z macierzy sztywności. Między końcami pochodzą z równowagi pręta z jego obciążeniem, więc parabola momentów jest dokładna także w jednym długim elemencie.

## Pręty połączone z płytami {#tied algo bar plate results}
Płyta przekazuje siłę na żebro tylko w węzłach siatki, co dałoby wykres ze skokami. Program znajduje obciążenie liniowe t, zmienne liniowo między węzłami, które daje te same siły w węzłach:

$$\int N_i(s) t(s) ds = F_i$$

i wyznacza siły w pręcie z jego równowagi pod obciążeniem t. Nic nie jest uśredniane, a sumy są zachowane. Skoki zostają tam, gdzie są prawdziwe: przy podporach, siłach skupionych i dochodzących prętach. Tak samo jest z prętami z poślizgiem w bryłach.

![Siła poprzeczna w żebrze przed rozłożeniem i po nim](svg:tied)

## Płyty {#plates algo plate results}
Momenty i siły są wyznaczane w każdym elemencie w osiach lokalnych i uśredniane w węzłach między elementami jednej płaszczyzny. Tam, gdzie zmienia się grubość, płaszczyzna albo materiał, każda strona zachowuje swoją wartość. Znaczniki ekstremów pokazują wartości w węzłach.

Siły poprzeczne pochodzą z elementów z odkształceniem od ścinania; przy ostrych narożach i podporach punktowych rosną z gęstością siatki, tak jak w teorii. Dlatego wymiarowanie używa [średniej na pewnej szerokości](algo-rc-punching#shear).

## Naprężenia w prętach {#stress algo bar results}
$$\sigma = \frac{N}{A} + \frac{M_y}{I_y} z + \frac{M_z}{I_z} y$$

w narożu przekroju o największej wartości bezwzględnej; skręcania i ścinania tu nie ma.

## Reakcje {#reactions algo reaction results}
Reakcja węzła to to, czego brakuje do jego równowagi. Gdy węzeł należy do kilku podpór, reakcja trafia do tej, która trzyma go sztywno – najpierw do punktu, potem do linii i powierzchni według długości i pola – a do sprężyn według ich sztywności. Suma po podporach zawsze równa się reakcjom węzłów, a te równoważą obciążenie.

=== algo-combinations | Kombinacje i obwiednie | współczynnik częściowy psi 6.10a 6.10b 6.14b gamma tablica obwiednia metoda pn-en 1990
> Współczynniki częściowe, ψ, zasady jednoczesnego działania i sposób szukania obwiedni.

## Wyrażenia i współczynniki {#factors algo combo}
| Zestaw | Wyrażenie | γG niekorzystne / korzystne | γQ |
| --- | --- | --- | --- |
| STR | 6.10a i 6.10b | 1,35 / 1,0; w 6.10b ξ·γG = 1,15 | 1,5 |
| STR, prostsza zasada | 6.10 | 1,35 / 1,0 | 1,5 |
| EQU | 6.10 | 1,1 / 0,9 | 1,5 |
| GEO | 6.10, zestaw C | 1,0 / 1,0 | 1,3 |
| wyjątkowa | 6.11b | 1,0 | ψ₁ dla głównego, ψ₂ dla pozostałych |
| charakterystyczna | 6.14b | 1,0 | 1,0 główne, ψ₀ pozostałe |
| częsta | 6.15b | 1,0 | ψ₁ główne, ψ₂ pozostałe |
| quasi-stała | 6.16b | 1,0 | ψ₂ |

W 6.10a każde oddziaływanie zmienne ma ψ₀; w 6.10b główne ma pełną wartość.

## Współczynniki ψ {#psi ref combo}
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
- Wszystkie przypadki stałe działają zawsze. W jednej grupie mają wspólny współczynnik, różne grupy mają osobne.
- Obciążenia użytkowe są jednym oddziaływaniem: wszystkie są główne albo wszystkie towarzyszące, a każdego przypadku może nie być.
- Naraz działa jeden przypadek śniegu i jeden wiatru. Dachy kategorii H nigdy nie działają ze śniegiem ani wiatrem.
- Naraz jeden przypadek wyjątkowy, tylko w kombinacjach wyjątkowych.

Kombinacje leżące między innymi, które w modelu liniowym nie mogą zdecydować, są pomijane. Najdłuższa lista ma 5000 pozycji.

## Obwiednie {#envelope algo combo results}
W modelu liniowym każda wartość to suma przypadków razy współczynniki, a największej i najmniejszej szuka się w każdym miejscu osobno, razem z kombinacją. Sąsiednie miejsca mogą więc pochodzić z różnych kombinacji, a obwiednia nie ma deformacji. W modelu nieliniowym obwiednia powstaje z kombinacji rozwiązanych po kolei.

![Obwiednia momentów ramy z wszystkich kombinacji](envelope)
