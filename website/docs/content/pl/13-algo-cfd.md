=== algo-cfd-wind | Wiatr z symulacji – metoda | cfd lattice boltzmann kumulanty les turbulencja siatka obszar ciśnienie szczytowe algorytm
> Rozdział opisuje symulację turbulentnego opływu konstrukcji powietrzem oraz wyznaczanie z niej zastępczego obciążenia statycznego.

## Zakres {#scope concept cfd wind}
Tablice normy podają współczynniki ciśnienia dla prostych kształtów. Dla innych PN-EN 1991-1-4, 1.5(1), dopuszcza metody numeryczne sprawdzone lub odpowiednio uzasadnione. Symulacja zastępuje wyłącznie współczynniki: prędkość wiatru, jej profil i turbulencję nadal przyjmuje się z normy dla danego miejsca.

^ Etapy obliczeń dla jednego kierunku wiatru
| Etap | Działanie |
| --- | --- |
| 1 | model zostaje umieszczony w wirtualnym tunelu aerodynamicznym i obrócony do wiatru |
| 2 | napływa turbulentne powietrze o profilu zgodnym z normą |
| 3 | po ustaleniu się przepływu rejestruje się średnią i odchylenie ciśnienia na wszystkich ścianach |
| 4 | podmuchy większe od tunelu dodaje się obliczeniowo |
| 5 | ciśnienie szczytowe odnosi się do $q_p(h)$ i przykłada do modelu jako obciążenie |

## Symulacja powietrza {#flow algo cfd wind}
Przepływ wyznacza się siatkową metodą Boltzmanna. W każdej sześciennej komórce śledzi się funkcje rozkładu $f_i$ dla 27 prędkości $\mathbf{c}_i$ (siatka D3Q27). W jednym kroku ulegają one zderzeniu i przechodzą do sąsiednich komórek:
$$f_i(\mathbf{x} + \mathbf{c}_i \Delta t, t + \Delta t) = f_i(\mathbf{x}, t) + \Omega_i(f)$$ {lbm}
Gęstość i prędkość powietrza są ich sumami:
$$\rho = \sum_i f_i, \quad \rho \mathbf{u} = \sum_i f_i \mathbf{c}_i$$ {moments}
Przy prędkościach małych w porównaniu z prędkością dźwięku postępowanie to daje rozwiązania równań Naviera–Stokesa. Zderzenie $\Omega_i$ wykonuje się w przestrzeni kumulantów [@geier], co zapewnia stabilność przy dużych liczbach Reynoldsa, właściwych dla wiatru.

Wiry większe od komórki są odtwarzane w czasie (symulacja dużych wirów, LES). Wpływ mniejszych zastępuje dodatkowa lepkość [@smag]:
$$\nu_t = (C_s \Delta)^2 |\mathbf{S}|, \quad C_s = 0,08$$ {smagorinsky}
gdzie $\Delta$ jest wymiarem komórki, a $|\mathbf{S}|$ szybkością odkształcenia.

## Obszar i siatka {#domain algo cfd}
Obszar sięga od 3h przed modelem do 6h za nim, gdzie h jest wysokością. Budynek otaczają dwie siatki zagnieżdżone, każda o komórkach dwukrotnie mniejszych od poprzedniej, połączone z zachowaniem masy [@rohde]; przy ścianach leży kolejna, dwukrotnie drobniejsza warstwa komórek. Uwzględnia się rzeczywistą odległość ściany od środka komórki [@bouzidi], dzięki czemu ściany ukośne nie są zastępowane schodkami. Przy ścianach prędkość zmienia się logarytmicznie, z chropowatością 2 mm, a przy terenie – z chropowatością kategorii terenu.

![Obszar symulacji w przekroju](svg:cfd)

## Wiatr, który napływa {#inflow algo cfd wind}
Prędkość średnia i intensywność turbulencji odpowiadają wybranemu terenowi [@ec1-4]:
$$v_m(z) = c_r(z) c_0(z) v_b, \quad I_v(z) = \frac{\sigma_v}{v_m(z)}$$ {inflow}
Podmuchy składa się z fal o losowych kierunkach i fazach, których energie odpowiadają widmu von Kármána ze skalą długości $L(z)$ według Załącznika B, wzór (B.1). Napływające powietrze ma zatem intensywność i wielkości podmuchów właściwe wiatrowi naturalnemu.

Podmuchy większe od obszaru nie mieszczą się w nim. Ich wpływ dodaje się później według teorii quasi-statycznej (częściowa symulacja turbulencji [@mooneghi]): powolna zmiana prędkości wiatru o część $I_L$ zmienia ciśnienie o $2 I_L$ jego wartości średniej.

## Od ciśnienia do obciążenia {#peak algo cfd wind loads}
W każdym punkcie powierzchni z zapisu otrzymuje się ciśnienie średnie $\bar{p}$ i odchylenie standardowe $\sigma_p$. Duże podmuchy włącza się do odchylenia:
$$\sigma = \sqrt{\sigma_p^2 + (2 I_L \bar{p})^2}$$ {sigma}
Wartość szczytowa jest średnią zwiększoną o 3,5 odchylenia w kierunku zgodnym z jej znakiem:
$$w = \bar{p} \pm 3,5 \sigma$$ {peak}
Liczba 3,5 jest zawarta w normie, w której $q_p = (1 + 7 I_v) q_m = (1 + 2 · 3,5 I_v) q_m$. Wynik zapisuje się jako współczynnik odniesiony do szczytowego ciśnienia prędkości na wysokości budynku:
$$c_{pe} = \frac{\bar{c}_p \pm 3,5 \sigma_c}{1 + 7 I_v(h)}, \quad w = q_p(h) (c_{pe} - c_{pi})$$ {cpe}
gdzie $\bar{c}_p$ i $\sigma_c$ są średnią i odchyleniem odniesionymi do średniego ciśnienia prędkości. Tak otrzymane współczynniki można bezpośrednio porównywać z tablicami normy.

Ekstrema w różnych miejscach nie występują jednocześnie. Przyłożenie ich razem jest po stronie bezpiecznej dla całkowitej siły działającej na budynek. W budynku zamkniętym ciśnienia wewnętrzne $c_{pi}$ = +0,2 i −0,3 rozpatruje się jako osobne przypadki.

## Odsłonięte pręty {#bars algo cfd wind bar}
Pręty kratownic są cieńsze od komórki. Zamiast ich kształtu wprowadza się siłę, z jaką hamują powietrze (metoda linii oddziaływań [@sorensen]):
$$F = \frac{1}{2} \rho c_f b v^2$$ {drag}
na jednostkę długości, ze współczynnikiem siły $c_f$ według PN-EN 1991-1-4, 7.6, 7.7 i 7.9, bez redukcji ze względu na smukłość. Osłanianie prętów przez stojące przed nimi wynika z przepływu. Spowolnienie powietrza przez sam pręt jest korygowane, tak że pojedynczy pręt otrzymuje obciążenie normowe.

## Siatka i czas {#grid concept cfd}
^ Poziomy dokładności
| Dokładność | Komórek na wysokość | Komórek wzdłuż modelu przy ścianach, co najmniej | Czas uśredniania [h/U] |
| --- | --- | --- | --- |
| szybka | 9 | 26 | 25 |
| zwykła | 13 | 36 | 40 |
| dokładna | 18 | 56 | 60 |
| najdokładniejsza | 26 | 84 | 60 |

Iloraz h/U jest czasem, w którym wiatr pokonuje odległość równą wysokości budynku. Dwukrotne zmniejszenie komórek zwiększa ich liczbę ośmiokrotnie, a liczbę kroków czasu dwukrotnie, dlatego czas obliczeń rośnie z czwartą potęgą dokładności.

## Ocena wyników {#accuracy limit cfd wind}
- Średni współczynnik na ścianie nawietrznej powinien wynosić od 0,7 do 0,9. Średni współczynnik ciśnienia wyraźnie większy od 1 jest fizycznie niemożliwy i wskazuje na błąd w modelu.
- Wyniki na dużych powierzchniach stabilizują się szybciej niż miejscowe ssania przy krawędziach i narożach, zależne od siatki. Do wymiarowania zamocowań okładzin pewniejsze są wartości normowe.
- Opływ kształtów zaokrąglonych zależy od liczby Reynoldsa, a miejsce oderwania odtwarza się mniej dokładnie niż przy ostrych krawędziach.
- Model stoi na płaskim terenie bez sąsiedniej zabudowy, chyba że została do niego włączona.

## Podstawa każdej wielkości {#basis ref cfd wind codes}
Tablica odróżnia wartości przyjęte z normy lub literatury od założeń twórcy programu. Wartości zależne od zadania (strefa, ciśnienie, wymiary) są przykładem; raport z konkretnych obliczeń zawiera własne.

@@basis wind

=== algo-cfd-snow | Śnieg z symulacji – metoda | zaspa symulacja prędkość tarcia wywiewanie nawiewanie cfd algorytm
> Rozdział opisuje wyznaczanie rozkładu śniegu przenoszonego przez wiatr na dachach o dowolnym kształcie.

## Zakres {#scope concept cfd snow}
Norma określa zaspy dla ośmiu typowych sytuacji. Dla innych kształtów rozkład wyznacza się z [symulacji wiatru](algo-cfd-wind): pole prędkości wskazuje miejsca, z których śnieg jest wywiewany, i te, w których się osadza. Ilość śniegu na gruncie $s_k$ pozostaje wartością normową.

## Układ równomierny {#even algo cfd snow}
Bez wiatru obciążenie wynosi $s = \mu_1(\alpha) s_k$ przy $C_e = C_t = 1$. Z dachów bez barier przeciwśnieżnych zsuwa się część śniegu przekraczająca $\mu_1(\alpha)$; jeżeli poniżej znajduje się niższy dach, śnieg spada na niego.

## Przenoszenie śniegu {#drift algo cfd snow}
Prędkość tarcia przy powierzchni wyznacza się z prędkości wiatru $u$ w odległości $z$ od dachu według rozkładu logarytmicznego:
$$u_* = \frac{\kappa u(z)}{\ln(z/z_0)}, \quad \kappa = 0,4$$ {ustar}
z chropowatością śniegu $z_0$ = 0,5 mm. Śnieg jest porywany, gdy $u_*$ przekracza wartość progową $u_{*t}$ = 0,2 m/s, właściwą dla świeżego śniegu. Strumień śniegu przenoszonego przez pasmo o jednostkowej szerokości [@pomeroy] wynosi
$$q = \frac{0,68 \rho}{g} \frac{u_{*t}}{u_*} (u_*^2 - u_{*t}^2)$$ {flux}
w kg/(m·s), przy czym stała 0,68 jest wyrażona w m/s. Strumień uśrednia się po prędkościach podmuchów.

Zmiana grubości pokrywy wynika z bilansu śniegu w komórce dachu:
$$\frac{\partial s}{\partial t} = s_f - g \nabla \cdot \mathbf{q}$$ {balance}
gdzie $s_f$ oznacza opad. Tam, gdzie strumień rośnie w kierunku wiatru, śnieg jest wywiewany; tam, gdzie maleje – za krawędzią, za kalenicą i przy ścianie – osadza się.

Za krawędzią przepływ odrywa się od dachu, a powietrze pod nim porusza się powoli w przeciwną stronę. Strumień wyznacza się tam z jednej czwartej prędkości panującej wyżej, a tarcie odbudowuje się na odcinku trzech długości strefy oderwania. Połowa śniegu przeniesionego przez krawędź pozostaje w osłonie za nią; reszta zostaje wywiana.

## Kształt zaspy {#shape algo cfd snow}
Osadzony śnieg wypełnia osłonięte miejsce od jego najgłębszej części, czyli od podstawy ściany lub dna kosza, a jego powierzchnia ma nachylenie 1:4, jak w [@asce7]. Zaspa nie jest wyższa od przeszkody, która ją powoduje. Ciężar objętościowy śniegu nawianego wynosi 2 kN/m³.

![Śnieg z wyższego dachu wypełnia osłonięte miejsce](svg:snow-shelter)

## Wiatr podczas opadu {#speed algo cfd snow}
Wielkość zasp nie rośnie stale z prędkością wiatru: słaby wiatr nie porusza śniegu, a silny wywiewa go z dachu całkowicie. Dla każdego kierunku bada się średnie prędkości od 4 do 10 m/s na wysokości 10 m, co 0,5 m/s, i wybiera tę, przy której w zaspach jest najwięcej śniegu. Jeżeli przy innej prędkości najgłębsza zaspa jest wyższa o ponad 15 %, powstaje drugi przypadek obciążenia. Jeżeli zaspy się nie tworzą, przyjmuje się najbardziej nierównomierny rozkład śniegu, np. z jedną połacią wywianą do czysta.

## Porównanie z normą {#compare concept cfd snow validation}
^ Największe wartości $s/s_k$ przy prędkości wiatru do 10 m/s
| Dach | Symulacja | Współczynnik kształtu z normy |
| --- | --- | --- |
| przy wyższej budowli | 2,4 | 2,75 |
| za attykami | 2,15 | 2,0 |
| kosz | 1,7 | 1,6 |
| łuk | 2,2 | 2,0 |
| przy przeszkodzie | 1,75 | 2,0 |
| za kalenicą 30° | 1,75 | 0,8 |

W pięciu przypadkach różnice nie przekraczają 13 %. Ostatni wiersz pokazuje rzeczywistą rozbieżność: norma nie przewiduje zaspy za kalenicą, choć uwzględnia układ nierównomierny z mniejszym obciążeniem jednej połaci.

## Ograniczenia {#limits limit cfd snow}
Zastosowanie wyników wymaga uzgodnienia z inwestorem i właściwym organem (PN-EN 1991-1-3, 1.5). Topnienia, zamarzania oraz kolejnych opadów przy różnych kierunkach wiatru nie symuluje się. Rzadka siatka zaniża zaspy przy uskokach dachów; obliczenia końcowe należy wykonać co najmniej z dokładnością zwykłą.

## Podstawa każdej wielkości {#basis ref cfd snow codes}
Wartości zależne od zadania są przykładem; raport z konkretnych obliczeń zawiera własne.

@@basis snow
