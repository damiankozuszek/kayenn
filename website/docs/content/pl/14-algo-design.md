=== algo-rc | Płyty i ściany – metoda | zbrojenie model warstwowy wood armer szerokość rys 7.3 ugięcie pełzanie redystrybucja uśrednianie algorytm pn-en 1992-1-1
> Od momentów w każdym elemencie do czterech warstw prętów, z rysami i ugięciem.

## Siły do wymiarowania {#forces algo rc}
W każdym elemencie sprawdzana jest każda kombinacja nośności i użytkowalności. Najpierw z siłami dzieją się trzy rzeczy:

- momenty nad słupem są uśredniane na pasmie: mniejsza z 3h i L/10, co najmniej 2h (KTH 2012); wewnątrz słupa decyduje jego lico,
- przy δ mniejszym od 1 momenty podporowe są redystrybuowane: płyta jest tam bardziej podatna, a model rozwiązany ponownie, więc siły zostają w równowadze,
- rozciąganie prętów jest przesuwane o al = d z powodu rys ukośnych (6.2.2(5)).

## Zbrojenie potrzebne {#required algo rc}
Przekrój jest modelem warstwowym: dwie zewnętrzne warstwy przenoszą momenty i siły w płaszczyźnie, razem ze skręcaniem, z betonowymi krzyżulcami pod kątem 45°. Dla samego zginania jest to znana zasada

$$m_{x,d} = m_x \pm |m_{xy}|, \quad m_{y,d} = m_y \pm |m_{xy}|$$

a pole wynika z prostokątnego wykresu naprężeń. Potem dochodzą: minimum (9.3.1.1, dla ścian 9.6), minimum ze względu na rysy (7.3.2), szerokość rys i granice naprężeń z 7.2. Decyduje największe, a mapa {Co decyduje o zbrojeniu} mówi, które.

![Płyta jako dwie warstwy przenoszące moment](svg:layers)

## Szerokość rys {#cracks algo rc crack}
Dla kombinacji quasi-stałej według 7.3.4:

$$w_k = s_{r,max} (\varepsilon_{sm} - \varepsilon_{cm})$$

Odkształcenia pochodzą z przekroju zarysowanego podzielonego na 40 warstw, z rysą prostopadłą do największego rozciągania; dla rys ukośnych do prętów rozstaw wynika z (7.15). Strona płyty ma rysę tylko tam, gdzie jej własne rozciąganie przekracza fctm, albo tam, gdzie rysa przechodzi przez całą płytę.

## Ugięcie {#deflection algo rc deflection}
Każdy element dostaje sztywność pomiędzy stanem niezarysowanym i zarysowanym według (7.18):

$$\zeta = 1 - \beta \left(\frac{\sigma_{sr}}{\sigma_s}\right)^2, \quad \beta = 0,5$$

z pełzaniem przez moduł efektywny i ze skurczem (Załącznik B). Płyta jest rozwiązywana z tymi sztywnościami do skutku, aż się ustalą. Ugięcie mierzy się od linii łączącej podpory przęsła, tak jak ogranicza je norma, a nie od pierwotnego poziomu.

![Krzywizna przyjęta między stanem bez rys i z rysą](svg:zeta)

## Ściany {#walls algo rc}
Długość efektywna wynika z Tablicy 12.1 na podstawie stropów i ścian poprzecznych modelu. Powyżej λlim metoda nominalnej krzywizny dodaje momenty drugiego rzędu w obie strony, z imperfekcją l₀/400.

## Zakotwienie, krawędzie i pożar {#detail algo rc fire}
Twoje pręty przenoszą pełną siłę dopiero w odległości lbd od końca (8.4), a bliżej liniowo mniej. Przy krawędziach obowiązuje to samo od krawędzi, z hakami, jeśli je wybierzesz. Pożar jest sprawdzany z Tablic 5.4, 5.8 i 5.9 PN-EN 1992-1-2.

## Podstawa każdej wielkości {#basis ref rc codes}
Liczby zależne od płyty są przykładem.

@@basis rc

=== algo-rc-punching | Przebicie i ścinanie – metoda | przebicie vrd,c obwód kontrolny beta trzpienie asw 6.4 6.2.2 algorytm pn-en 1992-1-1
> Obwody kontrolne znalezione z geometrii, współczynnik β z momentów i trzpienie ułożone według zasad normy.

## Miejsce i siła {#force algo punching}
Siła to to, co słup i podpora oddają płycie w węźle; dla słupa przechodzącego dalej jest to różnica między kondygnacjami. Przy końcach i narożach ścian oraz przy słupach z belkami jest to siła poprzeczna płyty wzdłuż obwodu.

## Sprawdzenie {#check algo punching}
$$v_{Ed} = \beta \frac{V_{Ed}}{u_1 d} \le v_{Rd,c} = \frac{0,18}{\gamma_C} k (100 \rho_l f_{ck})^{1/3} + 0,1 \sigma_{cp}$$

Obwód u₁ leży w odległości 2d od słupa. Program rysuje go wokół prawdziwego kształtu, prowadzi do wolnych krawędzi, gdy tak jest krócej, i wycina część za otworami bliższymi niż 6d. Przy licu słupa vEd nie może przekroczyć 0,4·ν·fcd.

β wynika z momentów przekazywanych płycie, wzory (6.39)–(6.46), albo jest stałą wartością z 6.4.3(6). Przy ścianach jest to najbardziej obciążona część obwodu podzielona przez średnią.

![Obwód kontrolny i zbrojenie wokół słupa](svg:punching)

## Trzpienie i strzemiona {#studs algo punching shear}
$$v_{Rd,cs} = 0,75 v_{Rd,c} + 1,5 \frac{d}{s_r} \frac{A_{sw} f_{ywd,ef}}{u_1 d} \le 1,5 v_{Rd,c}$$

Pierwszy obwód leży między 0,3d a 0,5d, następne najwyżej co 0,75d, aż do miejsca, gdzie wystarcza sam beton (1,5d przed obwodem zewnętrznym). Trzpienie są liczone jak pionowe strzemiona; większych nośności z ocen technicznych program nie stosuje.

## Ścinanie poza słupami {#shear algo shear}
Główna siła poprzeczna $v = \sqrt{v_x^2 + v_y^2}$ jest porównywana z vRd,c (6.2.2), z prętami rozciąganymi wzdłuż jej kierunku. Siła jest średnią z szerokości 4d w poprzek przepływu ścinania (założenie twórcy programu), bo szczyty w pojedynczych punktach sprężystej płyty nie mają sensu fizycznego. Bliżej niż d od podpory sprawdzane są tylko krzyżulce. Strzemiona wynikają z (6.8) i 9.3.2.

=== algo-rc-bars | Belki i słupy – metoda | zginanie dwukierunkowe strzemiona kąt krzyżulców cot theta skręcanie nominalna krzywizna drugi rząd smukłość algorytm pn-en 1992-1-1
> Dokładny przekrój z prętami, ścinanie z modelu kratownicy i efekty drugiego rzędu w słupach.

## Zginanie z siłą osiową {#bending algo rcbar}
Odkształcenia są liniowe na przekroju, beton ma wykres paraboliczno-prostokątny, a stal uplastycznia się bez wzmocnienia. N działa razem z oboma momentami. Belki są wymiarowane w każdym przekroju na długości, słupy z jednym układem prętów na kondygnacji.

## Ścinanie i skręcanie {#shear algo rcbar}
Gdy VRd,c nie wystarcza, siłę przenosi kratownica:

$$V_{Rd,s} = \frac{A_{sw}}{s} z f_{ywd} \cot\theta, \quad 1 \le \cot\theta \le 2$$

Program przyjmuje najbardziej płaskie krzyżulce, jakie wytrzyma beton. Dodatkowe rozciąganie 0,5·V·cot θ dochodzi do prętów podłużnych. Skręcanie działa na zastępczy przekrój cienkościenny; wykorzystania krzyżulców przez ścinanie i skręcanie się sumują.

![Kratownica w belce](svg:truss)

## Słupy {#columns algo rcbar}
Powyżej λlim = 20·A·B·C/√n metoda nominalnej krzywizny daje

$$M_{Ed} = M_{0Ed} + N_{Ed} (e_i + e_2), \quad e_2 = \frac{1}{r} \frac{l_0^2}{c}$$

z imperfekcją eᵢ = l₀/400. W budynku, który może się przechylać, moment drugiego rzędu działa także na końcach.

![Składniki momentu w smukłym słupie](svg:column2)

## Rysy i ugięcie {#service algo rcbar crack deflection}
Te same wzory co dla [płyt](algo-rc#cracks), w każdym przekroju. Ugięcie to podwójna całka średniej krzywizny między podporami, które program znajduje w modelu. Siły zostają z modelu sprężystego.

## Podstawa każdej wielkości {#basis ref rcbar codes}
@@basis rcb

=== algo-steel | Stal – metoda | klasa przekroju interakcja kij załącznik b zwichrzenie mcr chi szerokość efektywna algorytm pn-en 1993-1-1 1993-1-3
> Klasa przekroju, nośność, stateczność i ugięcie w każdym przekroju i kombinacji.

## Przekrój {#section algo steel}
Klasa jest wyznaczana dla sił z każdej kombinacji. Klasy 1 i 2 mają cechy plastyczne, klasa 3 sprężyste, klasa 4 efektywne (PN-EN 1993-1-5). Program szuka liczby, przez którą można by pomnożyć wszystkie siły naraz do osiągnięcia granicy; wykorzystanie to jej odwrotność. Powyżej połowy nośności na ścinanie nośność na zginanie jest zmniejszana.

## Wyboczenie pręta {#buckling algo steel buckling}
$$N_{b,Rd} = \chi \frac{A f_y}{\gamma_{M1}}, \quad \bar{\lambda} = \sqrt{\frac{A f_y}{N_{cr}}}$$

z krzywymi z Tablicy 6.2. Ncr wynika z [długości wyboczeniowych](algo-buckling#lengths); sprawdzane jest też wyboczenie skrętne i giętno-skrętne.

![Krzywe wyboczenia PN-EN 1993-1-1, Rys. 6.4](svg:chi)

## Zwichrzenie {#ltb algo steel}
χLT wynika z 6.3.2.3 z $\bar{\lambda}_{LT,0} = 0,4$ i β = 0,75 dla dwuteowników, a z metody ogólnej dla pozostałych. Moment krytyczny Mcr jest wyznaczany metodą energetyczną z prawdziwego wykresu momentów między miejscami trzymanymi z boku, z uwzględnieniem położenia obciążenia na przekroju.

## Zginanie ze ściskaniem {#interaction algo steel}
Wzory (6.61) i (6.62) ze współczynnikami kij z Załącznika B (metoda 2). W konstrukcji przechyłowej Cm = 0,9.

## Profile gięte na zimno {#cold algo steel}
Przekrój efektywny jest wyznaczany iteracyjnie: szerokości efektywne ścianek (wyboczenie lokalne) i zmniejszona grubość odgięcia (wyboczenie dystorsyjne). Zginanie ze ściskaniem:

$$\left(\frac{N_{Ed}}{N_{b,Rd}}\right)^{0,8} + \left(\frac{M_{Ed}}{M_{b,Rd}}\right)^{0,8} \le 1$$

## Podstawa każdej wielkości {#basis ref steel codes}
@@basis steel

=== algo-timber | Drewno – metoda | kmod kdef km kcrit kc zwęglenie przekrój zredukowany algorytm pn-en 1995-1-1 1995-1-2
> Wytrzymałość zależna od czasu obciążenia i wilgotności, stateczność, pełzanie i pożar.

## Wytrzymałość {#strength algo timber}
$$f_d = k_{mod} \frac{f_k}{\gamma_M}$$

kmod odpowiada najkrótszemu obciążeniu w kombinacji. Same obciążenia długotrwałe mają mniejsze kmod, więc każda kombinacja jest sprawdzana także bez krótszych obciążeń.

## Zginanie, siła osiowa i ścinanie {#section algo timber}
Wzory 6.2.3 i 6.2.4 z km = 0,7 dla prostokątów. Ścinanie używa szerokości zmniejszonej o pęknięcia przez kcr. Dla ścinania ze skręcaniem norma nie ma wzoru; program stosuje $\tau_{tor}/(k_{shape} f_{v,d}) + (\tau_d/f_{v,d})^2 \le 1$.

## Stateczność {#stability algo timber buckling}
kc według 6.3.2 z [długości wyboczeniowych](algo-buckling#lengths); kcrit według 6.3.3 z naprężenia krytycznego wyznaczonego dla prawdziwego wykresu momentów.

## Ugięcie {#deflection algo timber deflection}
$$w_{fin} = w_G (1 + k_{def}) + w_{Q,1} (1 + \psi_2 k_{def}) + \sum w_{Q,i} (\psi_0 + \psi_2 k_{def})$$

## Pożar {#fire algo timber fire}
Przekrój traci z każdej strony wystawionej na ogień $d_{ef} = \beta_n t + k_0 \cdot 7$ mm. Reszta jest sprawdzana z wytrzymałością o kwantylu 20 % i siłami pomnożonymi przez ηfi.

![Przekrój po pożarze](svg:charring)

## Podstawa każdej wielkości {#basis ref timber codes}
@@basis timber
