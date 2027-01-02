=== algo-rc | Płyty i ściany – metoda | zbrojenie model warstwowy wood armer szerokość rys 7.3 ugięcie pełzanie redystrybucja uśrednianie algorytm pn-en 1992-1-1
> Rozdział opisuje wymiarowanie płyt i ścian żelbetowych według PN-EN 1992-1-1 z Załącznikiem krajowym: siły do wymiarowania, zbrojenie potrzebne, szerokość rys, ugięcie płyty zarysowanej, efekty drugiego rzędu w ścianach, zakotwienie i warunki pożarowe.

## Zakres i oznaczenia {#scope ref rc}
Wymiarowanie przeprowadza się w każdym elemencie skończonym, dla dwóch prostopadłych kierunków prętów x, y i dwóch stron płyty, co daje cztery warstwy zbrojenia [@ec2].

^ Oznaczenia
| Symbol | Jednostka | Znaczenie |
| --- | --- | --- |
| $m_x$, $m_y$, $m_{xy}$ | kNm/m | momenty zginające i skręcający w kierunkach prętów |
| $n_x$, $n_y$, $n_{xy}$ | kN/m | siły w płaszczyźnie |
| $h$, $d$ | m | grubość płyty i wysokość użyteczna |
| $A_s$ | mm²/m | pole zbrojenia na jednostkę szerokości |
| $f_{ck}$, $f_{cd}$ | MPa | charakterystyczna i obliczeniowa wytrzymałość betonu na ściskanie |
| $f_{yk}$, $f_{yd}$ | MPa | charakterystyczna i obliczeniowa granica plastyczności stali |
| $f_{ctm}$ | MPa | średnia wytrzymałość betonu na rozciąganie |
| $w_k$ | mm | obliczeniowa szerokość rysy |

^ Współczynniki częściowe (2.4.2.4 z Załącznikiem krajowym)
| Sytuacja | $\gamma_C$ | $\gamma_S$ |
| --- | --- | --- |
| trwała i przejściowa | 1,4 | 1,15 |
| wyjątkowa | 1,2 | 1,0 |

Wytrzymałość obliczeniowa betonu wynosi $f_{cd} = \alpha_{cc} f_{ck} / \gamma_C$, gdzie $\alpha_{cc} = 1,0$.

^ Kolejność obliczeń
| Krok | Wynik |
| --- | --- |
| 1 | siły ze wszystkich kombinacji, uśrednione przy podporach i – na życzenie – po redystrybucji |
| 2 | zbrojenie ze względu na stany graniczne nośności |
| 3 | przesunięcie siły rozciągającej wywołane ścinaniem |
| 4 | zbrojenie minimalne |
| 5 | zwiększenie pola aż do spełnienia warunków szerokości rys i naprężeń |
| 6 | przebicie, ścinanie, ugięcie i pożar dla przyjętego zbrojenia |

## Siły do wymiarowania {#forces algo rc}
Siły w elementach skończonych transformuje się do kierunków prętów. Wymiarowanie poprzedzają trzy operacje.

**Uśrednianie nad podporami.** W płycie sprężystej moment nad podporą punktową rośnie nieograniczenie wraz z zagęszczaniem siatki. Momenty $m_x$ i $m_y$ uśrednia się więc na pasmie prostopadłym do prętów, o szerokości
$$b_w = \max(\min(3h, L/10), 2h)$$ {bw}
gdzie $L$ jest rozpiętością [@pacoste]. W obrysie słupa przyjmuje się wartość przy jego licu (5.3.2.2(3)). Użytkownik może podać inną szerokość lub wyłączyć uśrednianie.

**Redystrybucja.** Jeżeli podano współczynnik redystrybucji $\delta < 1$, momenty podporowe w stanach granicznych nośności zmniejsza się do $\delta$-krotności wartości sprężystej. Zmniejsza się w tym celu sztywność stref podporowych i ponownie rozwiązuje model, dzięki czemu siły po redystrybucji pozostają w równowadze z obciążeniem. Ograniczenie wynika z 5.5(4):
$$\delta \ge k_1 + k_2 \frac{x_u}{d}, \quad \delta \ge 0,7$$ {delta}
gdzie $k_1 = 0,44$ i $k_2 = 1,25$ dla betonu do C50/60.

**Przesunięcie siły rozciągającej.** Rysy ukośne zwiększają rozciąganie prętów. Potrzebną siłę rozciągającą przesuwa się wzdłuż prętów o $a_l = d$ w obie strony (6.2.2(5)). Wartości szczytowe się nie zmieniają; wydłuża się tylko odcinek, na którym pręty są potrzebne.

## Zbrojenie potrzebne {#required algo rc}
Przekrój traktuje się jak płytę warstwową (Załącznik F; Załącznik LL do PN-EN 1992-2). Dwie warstwy zewnętrzne przenoszą momenty i siły w płaszczyźnie jak tarcze, a ścinanie w płaszczyźnie każdej z nich przenoszą krzyżulce betonowe nachylone pod kątem 45°.

![Płyta jako dwie warstwy przenoszące moment](svg:layers)

Jeżeli $z$ oznacza ramię sił wewnętrznych, rozciąganie, które muszą przenieść pręty jednej warstwy w kierunku x, wynosi
$$f_x = \frac{n_x}{2} \pm \frac{m_x}{z} + \left|\frac{n_{xy}}{2} \pm \frac{m_{xy}}{z}\right|$$ {layer}
i analogicznie w kierunku y. Przy braku sił w płaszczyźnie otrzymuje się znane zależności Wooda i Armera:
$$m_{x,d} = m_x \pm |m_{xy}|, \quad m_{y,d} = m_y \pm |m_{xy}|$$ {armer}
Pole zbrojenia wynika z równowagi przekroju z prostokątnym wykresem naprężeń (3.1.7(3)). Dla betonu do C50/60 i samego zginania
$$\mu = \frac{m_d}{b d^2 f_{cd}}, \quad \omega = 1 - \sqrt{1 - 2\mu}, \quad A_s = \omega b d \frac{f_{cd}}{f_{yd}}$$ {as}
Ukośne ściskanie betonu ogranicza się do $\nu f_{cd}$.

*Przykład.* Płyta o $d$ = 170 mm, beton C30/37 ($f_{cd}$ = 21,4 MPa), stal B500 ($f_{yd}$ = 435 MPa), $m_x$ = 50 i $m_{xy}$ = 10 kNm/m. Ze wzoru (@armer) otrzymuje się $m_{x,d}$ = 60 kNm/m, a stąd $\mu = 0,060/(0,17^2 · 21,4) = 0,097$, $\omega = 0,102$ i $A_s$ = 856 mm²/m, np. pręty φ12 co 130 mm (870 mm²/m).

## Zbrojenie minimalne {#minimum algo rc}
^ Warunki konstrukcyjne uwzględniane w zbrojeniu potrzebnym
| Wymaganie | Wartość | Punkt |
| --- | --- | --- |
| minimum w płytach | $0,26 f_{ctm}/f_{yk} · d$, co najmniej $0,0013 d$ | 9.3.1.1, 9.2.1.1 |
| maksimum | $0,04 A_c$ | 9.2.1.1 |
| pręty poprzeczne | 20 % zbrojenia głównego | 9.3.1.1(2) |
| rozstaw prętów głównych | 3h, najwyżej 400 mm | 9.3.1.1(3) |
| rozstaw prętów poprzecznych | 3,5h, najwyżej 450 mm | 9.3.1.1(3) |
| ściany, pręty pionowe | $0,002 A_c$ | 9.6.2 |
| ściany, pręty poziome | 25 % pionowych, co najmniej $0,001 A_c$ | 9.6.3 |

Tam, gdzie ogranicza się zarysowanie, zbrojenie musi ponadto przejąć rozciąganie uwolnione w chwili powstania rysy (7.3.2):
$$A_{s,min} \sigma_s = k_c k f_{ct,eff} A_{ct}$$ {asmin}
Mapa {Co decyduje o zbrojeniu} pokazuje, które wymaganie jest miarodajne w danym miejscu.

## Szerokość rys {#cracks algo rc crack}
Szerokość rys wyznacza się dla kombinacji quasi-stałej według 7.3.4:
$$w_k = s_{r,max} (\varepsilon_{sm} - \varepsilon_{cm})$$ {wk}
Średnia różnica odkształceń uwzględnia pracę betonu rozciąganego między rysami:
$$\varepsilon_{sm} - \varepsilon_{cm} = \frac{1}{E_s} \left(\sigma_s - k_t \frac{f_{ct,eff}}{\rho_{p,eff}} (1 + \alpha_e \rho_{p,eff})\right) \ge 0,6 \frac{\sigma_s}{E_s}$$ {esm}
gdzie $k_t$ = 0,4 dla obciążeń długotrwałych, a największy rozstaw rys wynosi
$$s_{r,max} = 3,4 c + 0,425 k_1 k_2 \frac{\phi}{\rho_{p,eff}}$$ {srmax}
Tutaj $c$ oznacza otulinę, $\phi$ średnicę prętów, $\rho_{p,eff}$ stopień zbrojenia efektywnej strefy rozciąganej, $k_1$ = 0,8 dla prętów żebrowanych, a $k_2$ zależy od rozkładu odkształceń. Dla prętów rozstawionych szerzej niż $5(c + \phi/2)$ rozstaw rys wynosi $1,3(h - x)$.

Naprężenie w stali $\sigma_s$ oblicza się w przekroju zarysowanym, podzielonym na grubości na 40 warstw, z rysą prostopadłą do największego odkształcenia rozciągającego. Jeżeli rysa jest ukośna względem prętów, rozstawy obu kierunków łączy wzór (7.15).

Program zwiększa pole zbrojenia, aż $w_k$ zmieści się w granicy podanej przez użytkownika. Rysę na danej stronie przyjmuje się tylko wtedy, gdy jej własne rozciąganie przekracza $f_{ctm}$ albo gdy rysa przechodzi przez całą grubość. Jednocześnie ogranicza się naprężenia (7.2): w stali do $0,8 f_{yk}$ i w betonie do $f_{ck}$ w kombinacji charakterystycznej, a w betonie do $0,45 f_{ck}$ w kombinacji quasi-stałej.

## Ugięcie {#deflection algo rc deflection}
Zarysowanie może zwiększyć ugięcie płyty kilkukrotnie, dlatego płytę oblicza się ponownie ze sztywnością w stanie zarysowanym. Każdy element otrzymuje podatność pośrednią między stanem niezarysowanym (I) a w pełni zarysowanym (II), według wzorów (7.18) i (7.19):
$$\alpha = \zeta \alpha_{II} + (1 - \zeta) \alpha_I, \quad \zeta = 1 - \beta \left(\frac{\sigma_{sr}}{\sigma_s}\right)^2$$ {zeta}
gdzie $\sigma_{sr}$ jest naprężeniem w stali w chwili zarysowania, a $\beta$ = 0,5 dla obciążeń długotrwałych. Zależność przedstawia (@fig:zeta).

![Krzywizna przyjęta między stanem bez rys i z rysą](svg:zeta)

Wpływy długotrwałe uwzględnia efektywny moduł sprężystości i krzywizna od skurczu (7.4.3(5), (6)):
$$E_{c,eff} = \frac{E_{cm}}{1 + \varphi(\infty, t_0)}, \quad \frac{1}{r_{cs}} = \varepsilon_{cs} \alpha_e \frac{S}{I}$$ {creep}
Współczynnik pełzania i odkształcenie skurczowe wyznacza się według Załącznika B i punktu 3.1.4. Miejsce uznaje się za zarysowane, jeżeli zarysowała je kombinacja charakterystyczna, ponieważ rysa nie znika po zmniejszeniu obciążenia.

Sztywność zależy od momentów, a momenty od sztywności. Rozwiązanie powtarza się więc do uzyskania ich zgodności. Wynik mierzy się od linii łączącej podpory przęsła, zgodnie z definicją ugięcia w normie, a nie od położenia pierwotnego. Przęsła znajduje program; dodatkowe można wskazać.

## Ściany {#walls algo rc}
Długość efektywna ściany wynosi $l_0 = \beta l$, gdzie $\beta$ pochodzi z Tablicy 12.1 [@ec2]. Stropy i ściany poprzeczne program rozpoznaje w modelu.

^ Współczynnik β (12.6.5.1)
| Podparcie | β |
| --- | --- |
| krawędź górna i dolna | 1,0 |
| trzy krawędzie | $1 / (1 + (l/3b)^2)$ |
| cztery krawędzie, $b \ge l$ | $1 / (1 + (l/b)^2)$ |
| cztery krawędzie, $b < l$ | $b / 2l$ |
| wspornik | 2,0 |

Tutaj $l$ jest wysokością, a $b$ długością ściany. Jeżeli smukłość $\lambda = l_0 \sqrt{12} / h$ przekracza
$$\lambda_{lim} = \frac{20 A B C}{\sqrt{n}}, \quad n = \frac{N_{Ed}}{A_c f_{cd}}$$ {lamlim}
metoda nominalnej krzywizny (5.8.8) dodaje moment $N_{Ed} e_2$, kolejno w obu kierunkach; przyjmuje się $B$ = 1,1 i $C$ = 0,7. Imperfekcję $e_i = l_0/400$ uwzględnia się przy każdej smukłości. Współczynnik $K_r$ przyjmuje się równy 1, po stronie bezpiecznej.

## Zakotwienie, krawędzie i pożar {#detail algo rc fire}
Pręt podany przez użytkownika przenosi pełną siłę dopiero w odległości $l_{bd}$ od swojego końca; na tym odcinku siła rośnie liniowo (8.4, 9.2.1.3(3)):
$$l_{bd} = \alpha_1 \alpha_2 \frac{\phi}{4} \frac{f_{yd}}{f_{bd}}, \quad f_{bd} = 2,25 \eta_1 \eta_2 f_{ctd}$$ {lbd}
gdzie $\eta_1$ = 0,7 w słabych warunkach przyczepności, czyli dla prętów górnych w płytach grubszych niż 250 mm i dla prętów poziomych w ścianach. Przy krawędziach płyty i otworów ta sama zasada obowiązuje od krawędzi, z uwzględnieniem haków, jeżeli je przewidziano.

*Przykład.* Dla prostego pręta φ12 ze stali B500 w betonie C30/37 $f_{ctd} = 2,0/1,4 = 1,43$ MPa, a $f_{bd}$ = 3,21 MPa w dobrych warunkach; stąd przy $\alpha_1 = \alpha_2 = 1$ otrzymuje się $l_{bd} = (12/4) · 435/3,21 = 406$ mm.

Odporność ogniową sprawdza się metodą danych tabelarycznych [@ec2-fire]: grubość oraz odległość osi prętów od powierzchni ogrzewanej porównuje się z Tablicami 5.4 (ściany), 5.8 i 5.9 (płyty).

## Czego się nie sprawdza {#limits limit rc}
- doprowadzenia połowy zbrojenia przęsłowego do skrajnych podpór (9.3.1.2),
- zbrojenia poprzecznego na zakładach prętów o φ ≥ 20 mm (8.7.4.1),
- zasięgu prętów górnych płyt ciągłych oraz 20 % ciągłych prętów górnych płyt płaskich od klasy REI 90,
- stosunku sąsiednich rozpiętości od 0,5 do 2, wymaganego przy redystrybucji.

Elementy te sprawdza projektant.

## Podstawa każdej wielkości {#basis ref rc codes}
Wartości zależne od płyty są przykładem.

@@basis rc

=== algo-rc-punching | Przebicie i ścinanie – metoda | przebicie vrd,c obwód kontrolny beta trzpienie asw 6.4 6.2.2 algorytm pn-en 1992-1-1
> Rozdział opisuje sprawdzanie płyt na przebicie przy słupach, ścianach i obciążeniach skupionych, wymiarowanie trzpieni i strzemion oraz sprawdzanie ścinania poza podporami.

## Miejsce i siła {#force algo punching}
Miejsca przebicia program znajduje sam: są to słupy, podpory punktowe, końce i naroża ścian oraz obciążenia skupione. Siła $V_{Ed}$ jest siłą przekazywaną płycie w węźle. Dla słupa biegnącego powyżej płyty jest to różnica sił w słupie pod płytą i nad nią. Obciążenia działającego wewnątrz obwodu kontrolnego nie odejmuje się, co jest po stronie bezpiecznej.

Przy końcach i narożach ścian oraz przy słupach z belkami część siły dociera do podpory bezpośrednio. Siłę wyznacza się wtedy, całkując siły poprzeczne płyty wzdłuż obwodu kontrolnego.

## Sprawdzenie {#check algo punching}
Podstawowy obwód kontrolny $u_1$ leży w odległości $2d$ od pola obciążenia (6.4.2). Konstruuje się go wokół rzeczywistego kształtu podpory, doprowadza do krawędzi swobodnych, jeżeli daje to obwód krótszy, i zmniejsza o część zasłoniętą otworami leżącymi bliżej niż $6d$.

![Obwód kontrolny i zbrojenie wokół słupa](svg:punching)

Sprawdza się dwa warunki. Przy licu słupa:
$$\frac{\beta V_{Ed}}{u_0 d} \le v_{Rd,max} = 0,4 \nu f_{cd}, \quad \nu = 0,6 \left(1 - \frac{f_{ck}}{250}\right)$$ {vmax}
a na obwodzie kontrolnym, dla płyty bez zbrojenia na ścinanie:
$$v_{Ed} = \beta \frac{V_{Ed}}{u_1 d} \le v_{Rd,c} = \frac{0,18}{\gamma_C} k (100 \rho_l f_{ck})^{1/3} + 0,1 \sigma_{cp}$$ {vrdc}
gdzie $k = 1 + \sqrt{200/d} \le 2$ przy $d$ w milimetrach, $\rho_l = \sqrt{\rho_x \rho_y} \le 0,02$ jest stopniem zbrojenia rozciąganego, a $\sigma_{cp}$ średnim naprężeniem ściskającym w płycie. Pierwszy składnik jest nie mniejszy niż $0,035 k^{3/2} \sqrt{f_{ck}}$.

## Mimośród obciążenia {#beta algo punching}
Moment $M_{Ed}$ przekazywany między płytą a słupem powoduje nierównomierny rozkład ścinania na obwodzie, co wyraża współczynnik $\beta$ (6.4.3):
$$\beta = 1 + k \frac{M_{Ed}}{V_{Ed}} \frac{u_1}{W_1}, \quad W_1 = \int_0^{u_1} |e| dl$$ {beta}
gdzie $e$ jest odległością odcinka $dl$ od osi momentu, a $k$ zależy od proporcji słupa (Tablica 6.1). Dla słupów krawędziowych i narożnych obowiązują wzory (6.44)–(6.46).

^ Wartości stałe, które można wybrać zamiast obliczanych (6.4.3(6))
| Słup | β |
| --- | --- |
| wewnętrzny | 1,15 |
| krawędziowy | 1,4 |
| narożny | 1,5 |

Dla końców i naroży ścian norma nie podaje wartości. Współczynnik jest stosunkiem największej do średniej siły poprzecznej w odcinkach obwodu albo stałą 1,35 i 1,20 z załącznika niemieckiego.

*Przykład.* Słup wewnętrzny 400 × 400 mm, płyta o $d$ = 210 mm, C30/37, $\rho_l$ = 0,5 %, $V_{Ed}$ = 600 kN, β = 1,15. Obwód wynosi $u_1 = 4 · 400 + 2 \pi · 420 = 4239$ mm, a $v_{Ed} = 1,15 · 600000 / (4239 · 210) = 0,775$ MPa. Przy $k$ = 1,976 nośność wynosi $v_{Rd,c} = 0,1286 · 1,976 · 15^{1/3} = 0,627$ MPa. Potrzebne jest zatem zbrojenie na ścinanie; ponieważ $0,775 < 1,5 · 0,627 = 0,940$ MPa, można je zaprojektować bez zmiany grubości płyty.

## Trzpienie i strzemiona {#studs algo punching shear}
Nośność ze zbrojeniem na ścinanie wynosi (6.52):
$$v_{Rd,cs} = 0,75 v_{Rd,c} + 1,5 \frac{d}{s_r} \frac{A_{sw} f_{ywd,ef}}{u_1 d} \le 1,5 v_{Rd,c}$$ {vrdcs}
gdzie $A_{sw}$ jest polem jednego obwodu zbrojenia, $s_r$ rozstawem promieniowym, a $f_{ywd,ef} = 250 + 0,25 d \le f_{ywd}$ [MPa], przy $d$ w milimetrach.

^ Rozmieszczenie zbrojenia (9.4.3)
| Odległość | Wartość |
| --- | --- |
| pierwszego obwodu od lica słupa | 0,3d–0,5d |
| między obwodami | najwyżej 0,75d |
| w kierunku obwodowym, wewnątrz obwodu kontrolnego | najwyżej 1,5d |
| w kierunku obwodowym, na zewnątrz obwodu kontrolnego | najwyżej 2d |
| ostatniego obwodu od obwodu zewnętrznego $u_{out}$ | najwyżej 1,5d |
| liczba obwodów | co najmniej 2 |

Zbrojenie sięga do obwodu, na którym wystarcza sam beton, $u_{out} = \beta V_{Ed} / (v_{Rd,c} d)$. Jeżeli pozwala na to geometria, układ proponuje program. Trzpienie oblicza się jak strzemiona pionowe; większych nośności podanych w ocenach technicznych poszczególnych wyrobów nie stosuje się. Po przekroczeniu granicy $1,5 v_{Rd,c}$ program podaje najmniejszą wystarczającą grubość płyty.

W powyższym przykładzie ze wzoru (@vrdcs) otrzymuje się $A_{sw}/s_r$ = 2,85 mm²/mm, czyli 427 mm² na obwód przy $s_r$ = 150 mm. Największy rozstaw obwodowy, 315 mm, wymaga 14 trzpieni na obwodzie $u_1$, więc o ich liczbie decyduje rozstaw.

## Ścinanie poza słupami {#shear algo shear}
Główna siła poprzeczna i jej kierunek wynoszą
$$v = \sqrt{v_x^2 + v_y^2}, \quad \tan \theta = \frac{v_y}{v_x}$$ {princ}
Porównuje się ją z nośnością $v_{Rd,c}$ według 6.2.2, w której stopień zbrojenia rozciąganego w kierunku siły wynosi $\rho_l = \rho_x \cos^2\theta + \rho_y \sin^2\theta$. Wartości w pojedynczych punktach płyty sprężystej zależą od siatki, dlatego siłę uśrednia się na szerokości $4d$ prostopadle do jej kierunku (założenie twórcy programu).

W odległości mniejszej niż $d$ od lica podpory sprawdza się tylko krzyżulce ściskane (6.2.1(8)). Gdy beton nie wystarcza, strzemiona wynikają ze wzoru (6.8), z minimum i rozstawami według 9.3.2. W płytach cieńszych niż 200 mm zbrojenia na ścinanie się nie stosuje.

=== algo-rc-bars | Belki i słupy – metoda | zginanie dwukierunkowe strzemiona kąt krzyżulców cot theta skręcanie nominalna krzywizna drugi rząd smukłość algorytm pn-en 1992-1-1
> Rozdział opisuje wymiarowanie żelbetowych belek i słupów o przekroju prostokątnym i okrągłym: zginanie dwukierunkowe z siłą osiową, ścinanie, skręcanie, efekty drugiego rzędu, zarysowanie i ugięcie.

## Zakres {#scope ref rcbar}
^ Postępowanie przy wymiarowaniu
| Wielkość | Belka | Słup |
| --- | --- | --- |
| przekroje | na całej długości, w każdym punkcie obliczeniowym modelu | jeden układ prętów na kondygnacji |
| siły | $N$, $M_y$, $M_z$, $V_y$, $V_z$, $T$ z każdej kombinacji | jak w belkach, z momentami drugiego rzędu |
| pręty podłużne | dolne i górne, z przesunięciem siły rozciągającej | symetryczne lub podane przez użytkownika |
| zbrojenie poprzeczne | strzemiona o zmiennym rozstawie | strzemiona zagęszczone przy końcach kondygnacji |
| użytkowalność | rysy, naprężenia, ugięcie | rysy, naprężenia |

Współczynniki częściowe i wytrzymałości są takie same jak dla [płyt](algo-rc#scope).

## Zginanie z siłą osiową {#bending algo rcbar}
Rozkład odkształceń w przekroju jest liniowy:
$$\varepsilon(y, z) = \varepsilon_0 + \kappa_y z + \kappa_z y$$ {strain}
Beton ściskany ma wykres paraboliczno-prostokątny (3.1.7(1)), dla klas do C50/60
$$\sigma_c = f_{cd} \left(1 - \left(1 - \frac{\varepsilon_c}{0,002}\right)^2\right), \quad \varepsilon_c \le 0,002$$ {parabola}
i $\sigma_c = f_{cd}$ aż do odkształcenia 0,0035. Betonu rozciąganego nie uwzględnia się, a stal uplastycznia się przy $f_{yd}$ bez wzmocnienia. Nośność jest osiągnięta, gdy odkształcenie graniczne wystąpi w jednym z materiałów.

Trzy niewiadome wzoru (@strain) wyznacza się z jednoczesnej równowagi $N$, $M_y$ i $M_z$, na dokładnym kształcie przekroju z rzeczywistymi prętami. Zginania dwukierunkowego nie zastępuje się zatem przybliżonym wzorem interakcyjnym. Mimośród siły ściskającej jest nie mniejszy niż $h/30$ i 20 mm (6.1(4)).

W belkach potrzebną siłę rozciągającą zwiększa się o wpływ ścinania, $\Delta F_{td} = 0,5 V_{Ed} \cot\theta$, lecz nie ponad wartość dla największego momentu (6.2.3(7)).

## Ścinanie i skręcanie {#shear algo rcbar}
Bez strzemion obliczeniowych nośność wynosi $V_{Rd,c}$ według (6.2). Jeżeli nie wystarcza, całą siłę przenosi kratownica z krzyżulcami ściskanymi nachylonymi pod kątem $\theta$:
$$V_{Rd,s} = \frac{A_{sw}}{s} z f_{ywd} \cot\theta, \quad V_{Rd,max} = \frac{\alpha_{cw} b_w z \nu_1 f_{cd}}{\cot\theta + \tan\theta}$$ {vrds}
gdzie $z = 0,9 d$ i $1 \le \cot\theta \le 2$ zgodnie z Załącznikiem krajowym. Program przyjmuje największy $\cot\theta$, przy którym krzyżulce mieszczą się w $V_{Rd,max}$, ponieważ wymaga to najmniejszej liczby strzemion.

![Kratownica w belce](svg:truss)

*Przykład.* Belka o $b_w$ = 300 mm, $d$ = 450 mm, C30/37, $V_{Ed}$ = 200 kN. Przy $\cot\theta$ = 2 krzyżulce przenoszą $V_{Rd,max}$ = 550 kN, a potrzebne pole wynosi $A_{sw}/s = 200000 / (405 · 435 · 2) = 0,57$ mm²/mm: strzemiona dwucięte φ8 (101 mm²) co 175 mm.

Skręcanie przenosi zastępczy przekrój cienkościenny o polu $A_k$ ograniczonym linią środkową ścianek. Strumień ścinania $T_{Ed}/(2 A_k)$ daje dodatkowe strzemiona i pręty podłużne (6.3.2). Krzyżulce ściskane muszą spełniać warunek
$$\frac{T_{Ed}}{T_{Rd,max}} + \frac{V_{Ed}}{V_{Rd,max}} \le 1$$ {tv}

## Słupy {#columns algo rcbar}
Efekty drugiego rzędu pomija się, jeżeli smukłość nie przekracza granicy (5.13N):
$$\lambda_{lim} = \frac{20 A B C}{\sqrt{n}}, \quad A = \frac{1}{1 + 0,2 \varphi_{ef}}, \quad B = 1,1, \quad C = 1,7 - r_m$$ {lim}
gdzie $r_m$ jest stosunkiem momentów na końcach, $C$ = 0,7 w konstrukcjach przechyłowych, a $\varphi_{ef}$ efektywnym współczynnikiem pełzania. Powyżej granicy stosuje się metodę nominalnej krzywizny (5.8.8):
$$M_{Ed} = M_{0Ed} + N_{Ed} (e_i + e_2), \quad e_2 = \frac{1}{r} \frac{l_0^2}{10}, \quad \frac{1}{r} = K_r K_\varphi \frac{f_{yd}}{0,45 d E_s}$$ {e2}
z imperfekcją $e_i = l_0/400$; $K_r$ zależy od siły osiowej, a $K_\varphi$ od pełzania.

![Składniki momentu w smukłym słupie](svg:column2)

W konstrukcji stężonej moment drugiego rzędu działa w środku kondygnacji; w konstrukcji przechyłowej działa także na końcach. Konstrukcję uznaje się za przechyłową, jeżeli tak ją oznaczono lub jeżeli $l_0$ przekracza długość słupa. Imperfekcję przyjmuje się w jednym, niekorzystniejszym kierunku (5.8.9(2)). Długość efektywną podaje użytkownik jako wielokrotność wysokości kondygnacji.

*Przykład.* Słup 400 × 400 mm, C30/37, $N_{Ed}$ = 1000 kN, $l_0$ = 4,0 m. Wtedy $\lambda = 4,0/0,1155 = 34,6$ i $n = 1000/(0,16 · 21430) = 0,29$; przy $A$ = 0,7 i $C$ = 0,7 granica wynosi 20,0, należy więc uwzględnić efekty drugiego rzędu.

## Zasady konstruowania {#detail algo rcbar}
^ Warunki konstrukcyjne
| Wymaganie | Belki | Słupy |
| --- | --- | --- |
| minimum zbrojenia podłużnego | $0,26 f_{ctm}/f_{yk} b d$ oraz $0,0013 b d$ | $0,10 N_{Ed}/f_{yd}$ oraz $0,002 A_c$ |
| maksimum zbrojenia podłużnego | $0,04 A_c$ | $0,04 A_c$ |
| minimum strzemion | $\rho_w = 0,08 \sqrt{f_{ck}}/f_{yk}$ | – |
| największy rozstaw strzemion | $0,75 d$ | $20\phi$, krótszy bok, 400 mm; przy końcach 0,6 tej wartości |

Zalecenia wyrażone w normie słowem „powinno się”, np. liczbę ramion strzemion w szerokiej belce, można wyłączyć; raport je wymienia.

## Rysy i ugięcie {#service algo rcbar crack deflection}
Szerokość rys wyznacza się z [tych samych wzorów co w płytach](algo-rc#cracks), w każdym przekroju. Ugięcie otrzymuje się przez dwukrotne całkowanie średniej krzywizny wzdłuż belki:
$$w(x) = \int_0^x \int_0^\xi \frac{1}{r_m(\eta)} d\eta d\xi + C_1 x + C_2$$ {defl}
gdzie stałe wynikają z zerowych ugięć na podporach przęsła. Średnia krzywizna jest pośrednia między stanem niezarysowanym i zarysowanym według (7.18) oraz zawiera pełzanie i skurcz. Podporami są słupy, ściany, podpory modelu i belki poprzeczne rozpoznane przez program. Po zarysowaniu siły wewnętrzne nie podlegają redystrybucji.

## Czego się nie sprawdza {#limits limit rcbar}
Nie sprawdza się węzłów i docisku, zakładów, podłużnego ścinania między żebrem a płytą, średnic zagięcia prętów ani odporności ogniowej. Żebro pod płytą wymiaruje się jako prostokąt dla jego własnych sił $N$ i $M$; płyta współpracuje z nim w modelu, a nie przez szerokość efektywną.

## Podstawa każdej wielkości {#basis ref rcbar codes}
@@basis rcb

=== algo-steel | Stal – metoda | klasa przekroju interakcja kij załącznik b zwichrzenie mcr chi szerokość efektywna algorytm pn-en 1993-1-1 1993-1-3
> Rozdział opisuje sprawdzanie prętów stalowych według PN-EN 1993-1-1 z Załącznikiem krajowym: klasyfikację, nośność przekroju, wyboczenie giętne, skrętne i zwichrzenie, interakcję, profile gięte na zimno oraz ugięcie.

## Zakres i postępowanie {#scope ref steel}
Każdą kombinację stanu granicznego nośności sprawdza się w każdym punkcie obliczeniowym na długości pręta [@ec3]. Wynikiem dla pręta jest największe wykorzystanie wraz z kombinacją i miejscem, w którym występuje.

^ Postępowanie dla jednego pręta
| Krok | Sprawdzenie | Punkt |
| --- | --- | --- |
| 1 | klasa przekroju dla sił z kombinacji | 5.5 |
| 2 | nośność: $N$, $M_y$, $M_z$, $V_y$, $V_z$, $T$ łącznie | 6.2 |
| 3 | długości wyboczeniowe i siły krytyczne | 5.2.2(8), 6.3.1 |
| 4 | moment krytyczny i zwichrzenie | 6.3.2 |
| 5 | interakcja ściskania i zginania | 6.3.3, Załącznik B |
| 6 | niestateczność środnika smukłego przy ścinaniu | PN-EN 1993-1-5, 5 |
| 7 | ugięcie w kombinacjach charakterystycznych | 7.2.1 |

Współczynniki częściowe $\gamma_{M0}$ i $\gamma_{M1}$ są równe 1,0 (Załącznik krajowy). Dla ścianek grubszych niż 40 mm granicę plastyczności zmniejsza się (Tablica 3.1).

## Przekrój {#section algo steel}
Klasa określa, czy ścianki przekroju ulegną wyboczeniu, zanim rozwiną się odkształcenia plastyczne. Zależy od smukłości ścianki $c/t$, rozkładu naprężeń i $\varepsilon = \sqrt{235/f_y}$, dlatego wyznacza się ją osobno dla każdej kombinacji.

^ Przyjmowane charakterystyki
| Klasa | Nośność | Nośność na zginanie |
| --- | --- | --- |
| 1, 2 | plastyczna | $W_{pl} f_y / \gamma_{M0}$ |
| 3 | sprężysta | $W_{el} f_y / \gamma_{M0}$ |
| 4 | przekroju efektywnego [@ec3-5] | $W_{eff} f_y / \gamma_{M0}$ |

Przy zginaniu w dwóch płaszczyznach z siłą osiową dwuteowniki klasy 1 i 2 spełniają warunek (6.41):
$$\left(\frac{M_{y,Ed}}{M_{N,y,Rd}}\right)^\alpha + \left(\frac{M_{z,Ed}}{M_{N,z,Rd}}\right)^\beta \le 1$$ {biax}
Wyrażenie to jest nieliniowe, więc jego lewa strona nie pokazuje rzeczywistego zapasu. Program szuka zatem liczby $\eta$, przez którą można jednocześnie pomnożyć wszystkie siły do osiągnięcia granicy; wykorzystanie wynosi $1/\eta$.

Jeżeli siła poprzeczna przekracza połowę nośności na ścinanie, granicę plastyczności pola czynnego przy ścinaniu zmniejsza się, mnożąc ją przez $1 - \rho$, gdzie $\rho = (2 V_{Ed}/V_{pl,Rd} - 1)^2$ (6.2.8).

## Wyboczenie pręta {#buckling algo steel buckling}
$$N_{b,Rd} = \chi \frac{A f_y}{\gamma_{M1}}, \quad \bar{\lambda} = \sqrt{\frac{A f_y}{N_{cr}}}$$ {nb}
Współczynnik wyboczenia uwzględnia imperfekcje geometryczne i naprężenia własne:
$$\chi = \frac{1}{\Phi + \sqrt{\Phi^2 - \bar{\lambda}^2}} \le 1, \quad \Phi = 0,5 (1 + \alpha (\bar{\lambda} - 0,2) + \bar{\lambda}^2)$$ {chi}

^ Parametr imperfekcji (Tablica 6.1)
| Krzywa | $a_0$ | a | b | c | d |
| --- | --- | --- | --- | --- | --- |
| α | 0,13 | 0,21 | 0,34 | 0,49 | 0,76 |

![Krzywe wyboczenia PN-EN 1993-1-1, Rys. 6.4](svg:chi)

Siłę krytyczną $N_{cr}$ wyznacza się z [postaci wyboczenia całej konstrukcji](algo-buckling#lengths). Dla przekrojów otwartych sprawdza się również wyboczenie skrętne i giętno-skrętne.

*Przykład.* Słup HEB 200, S355, $L_{cr,z}$ = 4,0 m: $i_z$ = 50,7 mm, $\bar{\lambda}_z = (4000/50,7)/76,4 = 1,03$, krzywa c, $\chi_z$ = 0,521. Nośność wynosi $N_{b,Rd} = 0,521 · 7810 · 355 = 1445$ kN.

## Zwichrzenie {#ltb algo steel}
$$M_{b,Rd} = \chi_{LT} \frac{W_y f_y}{\gamma_{M1}}, \quad \bar{\lambda}_{LT} = \sqrt{\frac{W_y f_y}{M_{cr}}}$$ {mb}
Dla dwuteowników $\chi_{LT}$ wyznacza się według 6.3.2.3 z $\bar{\lambda}_{LT,0} = 0,4$, $\beta = 0,75$ i poprawką na wykres momentów; dla pozostałych przekrojów stosuje się metodę ogólną (6.3.2.2) z krzywą d.

Norma nie podaje wzoru na $M_{cr}$. Program wyznacza go metodą energetyczną: przemieszczenie boczne $v$ i kąt skręcenia $\phi$ między miejscami podparcia bocznego opisuje się szeregami sinusów, a moment krytyczny jest najmniejszym mnożnikiem rzeczywistego wykresu momentów, przy którym energia całkowita ma wartość stacjonarną. Dla stałego momentu i przekroju bisymetrycznego wynik jest zgodny z klasycznym wzorem
$$M_{cr} = \frac{\pi^2 E I_z}{L^2} \sqrt{\frac{I_w}{I_z} + \frac{L^2 G I_t}{\pi^2 E I_z}}$$ {mcr}
Uwzględnia się miejsce przyłożenia obciążenia poprzecznego: obciążenie pasa górnego zmniejsza $M_{cr}$, a pasa dolnego – zwiększa. Podparcia boczne program znajduje w modelu albo podaje je użytkownik.

## Zginanie ze ściskaniem {#interaction algo steel}
Stosuje się wzory (6.61) i (6.62) normy:
$$\frac{N_{Ed}}{\chi_y N_{Rk}} + k_{yy} \frac{M_{y,Ed}}{\chi_{LT} M_{y,Rk}} + k_{yz} \frac{M_{z,Ed}}{M_{z,Rk}} \le 1$$ {i61}
$$\frac{N_{Ed}}{\chi_z N_{Rk}} + k_{zy} \frac{M_{y,Ed}}{\chi_{LT} M_{y,Rk}} + k_{zz} \frac{M_{z,Ed}}{M_{z,Rk}} \le 1$$ {i62}
ze współczynnikami $k_{ij}$ z Załącznika B (metoda 2). Współczynniki równoważnego momentu $C_m$ wynikają z kształtu wykresu; w postaci, w której końce pręta się przesuwają, $C_m$ = 0,9. Dla przekrojów klasy 4 dodaje się moment wywołany przesunięciem środka ciężkości.

## Profile gięte na zimno {#cold algo steel}
Cienkie ścianki ulegają wyboczeniu lokalnemu, a pas z odgięciem może dodatkowo obracać się jako całość (wyboczenie dystorsyjne) [@ec3-3]. Przekrój efektywny wyznacza się iteracyjnie:

1. Dla bieżących naprężeń wyznacza się szerokości efektywne ścianek.
2. Odgięcie wraz z przyległą częścią pasa traktuje się jako pręt ściskany na podłożu sprężystym; współczynnik $\chi_d$ zmniejsza jego grubość.
3. Kroki 1 i 2 powtarza się, aż grubość przestanie się zmieniać.
4. Oblicza się charakterystyki przekroju efektywnego i przesunięcie jego środka ciężkości.

Zginanie ze ściskaniem sprawdza się według (6.36):
$$\left(\frac{N_{Ed}}{N_{b,Rd}}\right)^{0,8} + \left(\frac{M_{Ed}}{M_{b,Rd}}\right)^{0,8} \le 1$$ {cold}
Po podaniu długości oparcia sprawdza się również środnik pod miejscową siłą poprzeczną. Stężenia płatwi poszyciem nie uwzględnia się, co jest po stronie bezpiecznej.

## Ugięcie {#deflection algo steel deflection}
Ugięcie oblicza się w kombinacjach charakterystycznych, z uwzględnieniem odkształceń postaciowych, i mierzy od linii łączącej podpory belki, a na wsporniku – od jego zamocowania. Granica, domyślnie ułamek rozpiętości, jest parametrem ustalanym przez projektanta. W profilach giętych na zimno moment bezwładności zależy od poziomu naprężeń (PN-EN 1993-1-3, 7.1(3)).

## Czego się nie sprawdza {#limits limit steel}
Nie sprawdza się połączeń, przekrojów netto w miejscach otworów, sił skupionych na środnikach przekrojów walcowanych i spawanych, naprężeń od skręcania skrępowanego, zmęczenia, drgań ani odporności ogniowej.

## Podstawa każdej wielkości {#basis ref steel codes}
@@basis steel

=== algo-timber | Drewno – metoda | kmod kdef km kcrit kc zwęglenie przekrój zredukowany algorytm pn-en 1995-1-1 1995-1-2
> Rozdział opisuje sprawdzanie prętów z drewna litego i klejonego warstwowo według PN-EN 1995-1-1, a w warunkach pożaru – według PN-EN 1995-1-2.

## Wytrzymałość {#strength algo timber}
Wytrzymałość drewna zależy od czasu trwania obciążenia i od wilgotności [@ec5]:
$$f_d = k_{mod} \frac{f_k}{\gamma_M}$$ {fd}

^ Wartości dla drewna litego i klejonego warstwowo (Tablice 2.3, 3.1, 3.2)
| Wielkość | Klasa 1 | Klasa 2 | Klasa 3 |
| --- | --- | --- | --- |
| $k_{mod}$, obciążenie stałe | 0,60 | 0,60 | 0,50 |
| $k_{mod}$, długotrwałe | 0,70 | 0,70 | 0,55 |
| $k_{mod}$, średniotrwałe | 0,80 | 0,80 | 0,65 |
| $k_{mod}$, krótkotrwałe | 0,90 | 0,90 | 0,70 |
| $k_{mod}$, chwilowe | 1,10 | 1,10 | 0,90 |
| $k_{def}$ | 0,60 | 0,80 | 2,00 |

Współczynnik częściowy $\gamma_M$ wynosi 1,3 dla drewna litego i 1,25 dla klejonego, jeżeli użytkownik nie poda innej wartości. Współczynnik $k_{mod}$ odpowiada obciążeniu o najkrótszym czasie trwania w kombinacji (3.1.3(2)). Kombinacja bez obciążeń krótkotrwałych daje mniejsze siły, ale i mniejszy $k_{mod}$, więc może być miarodajna; dlatego każdą kombinację sprawdza się także bez jej krótszych obciążeń.

Dla elementów o wysokości przy zginaniu mniejszej niż 150 mm (drewno lite) lub 600 mm (klejone) wytrzymałość zwiększa współczynnik $k_h$; można go wyłączyć.

## Zginanie, siła osiowa i ścinanie {#section algo timber}
Zginanie z rozciąganiem sprawdza się według wzorów (6.17), (6.18), a ze ściskaniem – (6.19), (6.20), np.
$$\left(\frac{\sigma_{c,0,d}}{f_{c,0,d}}\right)^2 + \frac{\sigma_{m,y,d}}{f_{m,y,d}} + k_m \frac{\sigma_{m,z,d}}{f_{m,z,d}} \le 1$$ {m619}
gdzie $k_m$ = 0,7 dla przekrojów prostokątnych. W drugim warunku $k_m$ występuje przy drugim składniku zginania.

Naprężenie styczne wyznacza się dla szerokości zmniejszonej o pęknięcia:
$$\tau_d = \frac{1,5 V_d}{k_{cr} b h} \le f_{v,d}$$ {tau}
gdzie domyślnie $k_{cr}$ = 0,67. Dla ścinania ze skręcaniem norma nie zawiera wzoru; program stosuje, jako założenie jego twórcy,
$$\frac{\tau_{tor,d}}{k_{shape} f_{v,d}} + \left(\frac{\tau_d}{f_{v,d}}\right)^2 \le 1$$ {tors}

*Przykład.* Belka stropowa 100 × 240 mm, C24, klasa użytkowania 1, obciążenie średniotrwałe, $M_d$ = 10 kNm. Wtedy $f_{m,d} = 0,8 · 24/1,3 = 14,8$ MPa, $\sigma_{m,d} = 10 · 10^6 / 960000 = 10,4$ MPa, a wykorzystanie wynosi 71 %.

## Stateczność {#stability algo timber buckling}
Współczynnik $k_c$ dla elementu ściskanego wyznacza się według 6.3.2:
$$k_c = \frac{1}{k + \sqrt{k^2 - \lambda_{rel}^2}}, \quad k = 0,5 (1 + \beta_c (\lambda_{rel} - 0,3) + \lambda_{rel}^2)$$ {kc}
gdzie $\beta_c$ = 0,2 dla drewna litego i 0,1 dla klejonego. Smukłość względna wynosi
$$\lambda_{rel} = \frac{\lambda}{\pi} \sqrt{\frac{f_{c,0,k}}{E_{0,05}}}$$ {lrel}
a smukłość $\lambda$ wynika z [długości wyboczeniowych](algo-buckling#lengths) wyznaczonych dla całej konstrukcji.

Zwichrzenie opisuje współczynnik $k_{crit}$ (6.3.3), zależny od $\lambda_{rel,m} = \sqrt{f_{m,k}/\sigma_{m,crit}}$:

^ Współczynnik zwichrzenia (6.34)
| $\lambda_{rel,m}$ | $k_{crit}$ |
| --- | --- |
| do 0,75 | 1 |
| 0,75–1,4 | $1,56 - 0,75 \lambda_{rel,m}$ |
| powyżej 1,4 | $1 / \lambda_{rel,m}^2$ |

Naprężenie krytyczne $\sigma_{m,crit}$ oblicza się metodą energetyczną z rzeczywistego wykresu momentów, jak dla [stali](algo-steel#ltb), z $E_{0,05}$ i $G_{0,05}$, zamiast przyjmować długości efektywne z Tablicy 6.1.

## Ugięcie {#deflection algo timber deflection}
Sprawdza się dwie wartości: ugięcie chwilowe w kombinacjach charakterystycznych oraz ugięcie końcowe, zawierające pełzanie (2.2.3(5)):
$$w_{fin} = w_G (1 + k_{def}) + w_{Q,1} (1 + \psi_{2,1} k_{def}) + \sum_{i>1} w_{Q,i} (\psi_{0,i} + \psi_{2,i} k_{def})$$ {wfin}
Każda z granic jest parametrem ustalanym przez projektanta. Odkształcenia postaciowe uwzględnia się, ponieważ moduł ścinania drewna jest mały w porównaniu z $E$.

## Pożar {#fire algo timber fire}
Stosuje się metodę przekroju zredukowanego [@ec5-fire]. Z każdej strony wystawionej na ogień ubywa głębokość
$$d_{ef} = \beta_n t + k_0 d_0, \quad d_0 = 7 mm$$ {def}
gdzie $\beta_n$ jest umowną prędkością zwęglania, np. 0,8 mm/min dla drewna iglastego i 0,7 mm/min dla klejonego warstwowo, a $k_0$ rośnie do 1 w ciągu pierwszych 20 minut.

![Przekrój po pożarze](svg:charring)

Pozostały przekrój sprawdza się z wytrzymałością o kwantylu 20 %, $f_{20} = k_{fi} f_k$, gdzie $k_{fi}$ wynosi 1,25 dla drewna litego i 1,15 dla klejonego, przy $k_{mod,fi} = \gamma_{M,fi} = 1$. Siły pochodzą z kombinacji podstawowych pomnożonych przez $\eta_{fi}$, domyślnie 0,6.

*Przykład.* Belka klejona 180 × 720 mm ogrzewana z trzech stron przez 30 minut: $d_{ef} = 0,7 · 30 + 7 = 28$ mm, a przekrój, który pozostaje, ma wymiary 124 × 692 mm.

## Czego się nie sprawdza {#limits limit timber}
Nie sprawdza się połączeń, docisku w poprzek włókien na podporach, podcięć, belek o zmiennej wysokości i zakrzywionych ani drgań stropów.

## Podstawa każdej wielkości {#basis ref timber codes}
@@basis timber
