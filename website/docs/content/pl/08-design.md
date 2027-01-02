=== rc-plates | Płyty i ściany żelbetowe | zbrojenie żelbet strop ściana pręty pole zbrojenia rysy ugięcie otulina wymiarowanie eurokod 2
> Zbrojenie potrzebne, szerokość rys i ugięcie płyt i ścian według PN-EN 1992-1-1 wraz ze sprawdzeniem zbrojenia przyjętego przez użytkownika.

![Potrzebne zbrojenie stropu](rc-area)

## Wymiarowanie stropu albo ściany {#design way rc}
Najpierw należy obliczyć statykę z [kombinacjami](combinations). Następnie:

1. Włączyć {Dodatki → Zbrojenie elementów żelbetowych} i przejść do trybu {Zbrojenie}.
2. Zaznaczyć płyty i kliknąć {Wymiaruj zaznaczone} albo zwymiarować wszystkie betonowe z menu {Zbrojenie}.
3. Ustawić otulinę, średnice i szerokość rys. {Więcej parametrów} pokazuje pozostałe; stropy i ściany mają osobne zestawy.
4. Kliknąć {Przelicz zbrojenie}. Zbrojenie jest przeliczane wyłącznie tym przyciskiem; program informuje, gdy jest nieaktualne.
5. Obejrzeć „Sprawdzenia” w palecie: dla każdej płyty wykorzystanie zginania, rys, ugięcia, ścinania, przebicia, wyboczenia ścian, pożaru i zakotwienia. Kliknięcie pokazuje miejsce miarodajne.

![Paleta wymiarowania ze sprawdzeniami](rc-panel)

## Odczytywanie map {#maps howto rc results}
Należy wybrać warstwę (dół albo góra, kierunek x albo y) i mapę: pole w cm²/m, rozstaw dla wybranej średnicy, warunek miarodajny, szerokość rys, naprężenia. Dół to strona przeciwna do osi lokalnej z. {Odczyt} pokazuje pręty wszystkich warstw w punkcie.

![Szerokość rys na stropie](rc-cracks)

## Zbrojenie przyjęte przez użytkownika {#bars howto rc}
W części z własnym zbrojeniem należy wybrać warstwę, średnicę i rozstaw, a potem narysować prostokąt albo dowolny obszar lub zazbroić całą płytę. Pręty ułożone jedne na drugich sumują się. Tam, gdzie jest ich za mało, program zachowuje zbrojenie obliczone i pokazuje brakujące pole; opcja {Sprawdzaj tylko ułożone pręty} uwzględnia wyłącznie pręty użytkownika.

Po kliknięciu obrysu można zmienić parametry obszaru, przeciągnąć jego narożniki albo usunąć go klawiszem Delete.

![Własne pręty nad słupami](rc-own)

## Ugięcie zarysowanej płyty {#deflection way rc deflection}
Należy wybrać {Zbrojenie → Sprawdź ugięcie}. Program wyznacza sztywność każdego zarysowanego elementu z pełzaniem i skurczem, a z nią ugięcie całej płyty. Przęsła rozpoznaje automatycznie; dodatkowe rysuje się narzędziem {Przęsło}.

![Ugięcie zarysowanego stropu](rc-deflection)

## Pożar {#fire howto rc fire}
Należy wybrać w parametrach wymaganą odporność. Grubość płyty i odległość osi prętów są sprawdzane z tablic PN-EN 1992-1-2.

## Parametry wpływające na ilość zbrojenia {#settings concept rc}
- uśrednianie momentów nad słupami,
- redystrybucja momentów δ,
- przesunięcie siły rozciągającej z powodu ścinania,
- zbrojenie minimalne na całej płycie i ze względu na rysy,
- haki na krawędziach.

Wszystkie wymienia strona [Parametry wymiarowania](parameters#rc). Wzory są na stronie [Płyty i ściany – metoda](algo-rc).

> Nie są sprawdzane: doprowadzenie połowy prętów przęsłowych do podpór skrajnych (9.3.1.2) i zbrojenie poprzeczne zakładów.

## Otulina {#cover concept rc}
Otulina nominalna wpisywana w parametrach wynika z PN-EN 1992-1-1, 4.4.1:
$$c_{nom} = c_{min} + \Delta c_{dev}, \quad c_{min} = \max(c_{min,b}, c_{min,dur}, 10 mm)$$ {cover}
gdzie $c_{min,b}$ jest średnicą pręta, $c_{min,dur}$ zależy od klasy ekspozycji, a $\Delta c_{dev}$ zwykle wynosi 10 mm.

*Przykład.* Strop wewnętrzny (XC1, klasa konstrukcji S4) z prętami φ12: $c_{min}$ = max(12, 15, 10) = 15 mm i $c_{nom}$ = 25 mm.

## Pola zbrojenia {#areas ref rc}
^ Pole przekroju prętów [mm²/m]
| Rozstaw [mm] | φ8 | φ10 | φ12 | φ16 | φ20 | φ25 |
| --- | --- | --- | --- | --- | --- | --- |
| 100 | 503 | 785 | 1131 | 2011 | 3142 | 4909 |
| 125 | 402 | 628 | 905 | 1608 | 2513 | 3927 |
| 150 | 335 | 524 | 754 | 1340 | 2094 | 3272 |
| 200 | 251 | 393 | 565 | 1005 | 1571 | 2454 |
| 250 | 201 | 314 | 452 | 804 | 1257 | 1963 |

Wartości ułatwiają dobór prętów na podstawie mapy zbrojenia potrzebnego. 100 mm²/m to 1 cm²/m.

=== rc-punching | Przebicie, ścinanie i trzpienie | przebicie ścinanie słup strop płaski trzpień strzemię głowica obwód kontrolny
> Miejsca przebicia program rozpoznaje i sprawdza automatycznie; gdy sam beton nie wystarcza, proponuje trzpienie lub strzemiona.

![Przebicie przy słupach stropu płaskiego](rc-punch)

## Sprawdzenie przebicia {#check way punching rc}
Przebicie liczy się razem ze zbrojeniem płyty; wyniki pokazuje {Zbrojenie → Przebicie}. Miejsca program znajduje w modelu: słupy, podpory punktowe, końce i naroża ścian oraz siły skupione. Dla każdego podawane są wykorzystanie, obwody kontrolne i warunek miarodajny.

Podpora punktowa i siła punktowa wymagają podania pola nacisku, które wpisuje się po kliknięciu miejsca. Głowicę nad słupem modeluje się jako grubszy fragment płyty.

## Trzpienie i strzemiona {#studs way punching shear rc}
Tam, gdzie nośność betonu nie wystarcza, program proponuje trzpienie, o ile pozwalają na to norma i grubość płyty. Można zmienić średnicę, liczbę na obwodzie, liczbę obwodów i rozstaw albo wybrać strzemiona. Zmiany i usunięcia dokonane przez użytkownika są zachowywane; {Zbrojenie → Dobierz zbrojenie na przebicie i ścinanie} proponuje wszystko od nowa.

Gdy nie wystarczą nawet najgęstsze trzpienie, komunikat podaje grubość płyty, która by wystarczyła.

![Obwody kontrolne i ułożone trzpienie](rc-studs-zoom)

## Ścinanie poza przebiciem {#shear way shear rc}
{Zbrojenie → Ścinanie poza przebiciem} pokazuje wykorzystanie nośności płyty bez strzemion i potrzebne strzemiona. Zbrojenie na ścinanie jest możliwe w płytach o grubości co najmniej 200 mm.

![Wykorzystanie na ścinanie na całym stropie](rc-shear)

## Gdy przebicie jest przekroczone {#fail howto punching trouble}
Zaleca się rozpatrzyć kolejno: zwiększenie zbrojenia górnego nad słupem (zwiększa vRd,c), trzpienie, głowicę albo grubszą płytę, większy przekrój słupa, wyższą klasę betonu. Metodę opisuje strona [Przebicie i ścinanie – metoda](algo-rc-punching).

## Wpływ parametrów {#influence concept punching}
Nośność bez zbrojenia na ścinanie zależy od poniższych wielkości w różnym stopniu.

^ Wpływ zmiany na wykorzystanie nośności
| Zmiana | Wpływ na $v_{Ed}/v_{Rd,c}$ |
| --- | --- |
| dwukrotnie większe zbrojenie rozciągane nad słupem | × 0,79 |
| beton C40/50 zamiast C30/37 | × 0,91 |
| płyta o $d$ = 250 zamiast 210 mm, słup 400 × 400 | × 0,78 |
| słup 500 × 500 zamiast 400 × 400 mm, $d$ = 210 mm | × 0,91 |

Grubość płyty i zbrojenie górne są więc znacznie skuteczniejsze niż klasa betonu. Wartości wynikają z [warunku nośności](algo-rc-punching#check), dla $\rho_l$ nie większego niż 2 %.

=== rc-bars | Belki i słupy żelbetowe | belka słup pręty podłużne strzemiona ścinanie skręcanie zbrojenie żelbet
> Zbrojenie podłużne, strzemiona, zarysowanie i ugięcie żelbetowych belek i słupów według PN-EN 1992-1-1.

![Zbrojenie belki ze strzemionami](rc-bars)

## Wymiarowanie belek i słupów {#design way rcbar}
W trybie {Zbrojenie} należy wybrać belki i słupy zamiast płyt i ścian. Należy zaznaczyć pręty i kliknąć {Wymiaruj zaznaczone}, ustawić parametry i kliknąć {Przelicz zbrojenie}. Wymiarowane są betonowe przekroje prostokątne i kołowe.

Wykresy wzdłuż prętów pokazują zbrojenie potrzebne i przyjęte, wykorzystanie przekroju, strzemiona, rysy i ugięcie. {Odczyt} rysuje przekrój z prętami w wybranym miejscu.

## Całe pręty i strzemiona {#propose howto rcbar}
Program zamienia potrzebne pola na całe pręty i strefy strzemion. Propozycję można przyjąć i zmienić albo określić zbrojenie samodzielnie: liczbę, średnicę i odcinek belki, wskazywany dwoma kliknięciami ({Pręty na odcinku belki}, {Strzemiona na odcinku belki}). Pręty podłużne się sumują; strzemiona zastępują te ułożone tam wcześniej.

Zasięg zmienia się przez przeciągnięcie uchwytów na końcach odcinka albo wpisanie nowego wymiaru.

![Pręty przyjęte przez program](rc-bars-own) ![Strzemiona](rc-stirrups)

## Słupy {#columns howto rcbar}
Słup jest dzielony na kondygnacje, każda z jednym układem prętów. Należy podać długość efektywną jako część wysokości kondygnacji i zaznaczyć kierunki, w których budynek może się przechylać; momenty drugiego rzędu działają wtedy także na końcach.

## Zalecenia, które można wyłączyć {#rules howto rcbar}
Trzy zalecenia normy („zaleca się”) są na początku włączone: odstęp ramion w poprzek szerokiej belki, rozstaw strzemion przy skręcaniu i gęstsze strzemiona przy końcach słupów. Wyłączone są wypisane w raporcie. Warunków nośności nie można wyłączyć.

> Nie są sprawdzane: węzły, zakłady, ścinanie w styku żebra z płytą, pożar. Metodę opisuje strona [Belki i słupy – metoda](algo-rc-bars).

## Pola przekroju prętów {#areas ref rcbar}
^ Pole przekroju prętów [mm²]
| Liczba | φ10 | φ12 | φ16 | φ20 | φ25 | φ32 |
| --- | --- | --- | --- | --- | --- | --- |
| 2 | 157 | 226 | 402 | 628 | 982 | 1608 |
| 3 | 236 | 339 | 603 | 942 | 1473 | 2413 |
| 4 | 314 | 452 | 804 | 1257 | 1963 | 3217 |
| 5 | 393 | 565 | 1005 | 1571 | 2454 | 4021 |
| 6 | 471 | 679 | 1206 | 1885 | 2945 | 4825 |

## Długość efektywna słupów {#l0 concept rcbar buckling}
Długość efektywną podaje się jako wielokrotność wysokości kondygnacji (5.8.3.2).

^ Wartości teoretyczne
| Końce słupa | $l_0 / l$ |
| --- | --- |
| oba przegubowe, bez przesuwu | 1,0 |
| jeden utwierdzony, drugi przegubowy, bez przesuwu | 0,7 |
| oba utwierdzone, bez przesuwu | 0,5 |
| oba utwierdzone, z przesuwem | 1,0 |
| dół utwierdzony, góra swobodna | 2,0 |

Rzeczywiste węzły nigdy nie są całkowicie sztywne; w ramach stężonych przyjmuje się na ogół wartości 0,7–1,0, a w przechyłowych – większe od 1,0. Pomocna w ich ustaleniu jest [analiza wyboczenia](analyses#buckling) modelu: $l_0 = \pi \sqrt{EI / (\alpha_{cr} N)}$.

=== steel | Pręty stalowe | stal wymiarowanie eurokod 3 wyboczenie zwichrzenie cienkościenne zimnogięte płatew dobór przekroju
> Nośność, wyboczenie i ugięcie prętów stalowych według PN-EN 1993-1-1, a profili giętych na zimno według PN-EN 1993-1-3.

![Wykorzystanie prętów hali stalowej](steel)

## Wymiarowanie prętów stalowych {#design way steel}
Należy włączyć {Dodatki → Wymiarowanie prętów stalowych} i przejść do trybu {Stal}. Należy zaznaczyć pręty i kliknąć {Wymiaruj zaznaczone} albo zwymiarować wszystkie z menu. Kolory pokazują wykorzystanie; 1 to granica. Należy wybrać wykres: przekrój, ścinanie, stateczność, długości wyboczeniowe, klasę albo ugięcie.

{Odczyt} w punkcie podaje siły, kombinację i miarodajny punkt normy.

![Wyniki wymiarowania prętów stalowych](steel-panel)

## Dobór lżejszego przekroju {#propose howto steel section}
{Stal → Dobierz przekrój} znajduje najlżejszy przekrój z tej samej serii, który wystarcza. Wszystkie elementy o tym samym przekroju zmieniają się razem. Zmiana sztywności zmienia siły wewnętrzne, dlatego obliczenia i sprawdzenie trzeba powtórzyć.

## Długości wyboczeniowe {#lengths concept steel buckling}
Gdy pola są puste, długości wynikają z wyboczenia całej konstrukcji, osobno dla każdej kombinacji, dzięki czemu uwzględnia się przechył ramy. Własny współczynnik albo długość podaje się tylko wtedy, gdy uzasadnia to odrębna analiza. Szczegóły: [Długości wyboczeniowe](algo-buckling#lengths).

![Długości wyboczeniowe znalezione w konstrukcji](steel-lengths)

## Zwichrzenie {#ltb howto steel}
Program znajduje miejsca trzymane z boku: podpory, dochodzące pręty, płyty. Jeśli stężeń nie ma w modelu, należy podać ich rozstaw ręcznie albo zaznaczyć, że poszycie trzyma jeden lub oba pasy. Należy wybrać, czy obciążenie działa na górny pas, co jest mniej korzystne.

## Profile gięte na zimno {#cold way steel}
Ceowniki, kątowniki i zetowniki, z odgięciami i bez, są liczone z przekroju efektywnego, z wyboczeniem lokalnym i dystorsyjnym. Należy podać długość docisku na podporach, aby sprawdzić środnik pod siłami skupionymi. Współpraca płatwi z poszyciem nie jest liczona.

> Nie są sprawdzane: połączenia, otwory, siły na środniku profili walcowanych i spawanych, skręcanie skrępowane, pożar, zmęczenie. Metodę opisuje strona [Stal – metoda](algo-steel).

## Środki zaradcze po przekroczeniu nośności {#measures howto steel trouble}
Właściwa zmiana zależy od tego, które sprawdzenie jest miarodajne.

^ Miarodajne sprawdzenie i skuteczne środki
| Miarodajne | Skuteczne | Mało skuteczne |
| --- | --- | --- |
| przekrój, zginanie | większy wskaźnik wytrzymałości, wyższy gatunek stali | stężenia |
| ścinanie | grubszy środnik | szersze pasy |
| wyboczenie giętne | stężenia, większy promień bezwładności | wyższy gatunek stali w prętach smukłych |
| zwichrzenie | stężenie pasa ściskanego, szersze pasy | grubszy środnik |
| ugięcie | większy moment bezwładności, ciągłość | wyższy gatunek stali |
| przekrój klasy 4 | grubsze ścianki, niższy gatunek | – |

W prętach smukłych nośność zbliża się do siły krytycznej, która zależy od sztywności, a nie od wytrzymałości stali; stąd niewielka korzyść z wyższych gatunków.

## Granice ugięć {#limits-w concept steel deflection}
Norma nie narzuca wartości granicznych; uzgadnia się je z inwestorem (7.2.1). Wpisuje się je jako ułamek rozpiętości. Na wsporniku wynik odnosi się do jego długości od podpory.

=== timber | Pręty drewniane | drewno klejone wymiarowanie eurokod 5 kmod pożar klasa użytkowania krokiew belka
> Nośność, wyboczenie, ugięcie z pełzaniem i pożar drewna litego i klejonego według PN-EN 1995-1-1.

![Wykorzystanie belek drewnianych](timber)

## Wymiarowanie prętów drewnianych {#design way timber}
Należy włączyć {Dodatki → Wymiarowanie prętów drewnianych} i przejść do trybu {Drewno}. Należy zaznaczyć pręty, wybrać klasę użytkowania i odczytać wykorzystanie wzdłuż prętów. Wymiarowane są przekroje prostokątne i okrągłe klas C, D i GL.

Każda kombinacja jest sprawdzana także bez obciążeń krótkotrwałych, bo może zdecydować mniejszy kmod.

## Ugięcie {#deflection howto timber deflection}
Sprawdzane są dwie granice: ugięcie chwilowe i końcowe z pełzaniem. W parametrach podaje się je jako L podzielone przez liczbę.

![Ugięcie dachu drewnianego](timber-defl)

## Pożar {#fire howto timber fire}
Należy wybrać odporność od R 15 do R 120 i liczbę stron wystawionych na ogień. Przekrój jest zmniejszany o zwęglenie, a reszta sprawdzana dla mniejszego obciążenia w pożarze.

## Dobór przekroju {#propose howto timber section}
{Drewno → Dobierz przekrój} wyszukuje najmniejszy wystarczający przekrój; po jego zmianie obliczenia trzeba powtórzyć.

> Nie są sprawdzane: połączenia, docisk w poprzek włókien na podporach, podcięcia, belki o zmiennej wysokości i zakrzywione, drgania stropów. Metodę opisuje strona [Drewno – metoda](algo-timber).

## Klasy użytkowania i trwania obciążenia {#classes ref timber}
^ Klasy użytkowania (PN-EN 1995-1-1, 2.3.1.3)
| Klasa | Warunki | Przykłady |
| --- | --- | --- |
| 1 | wilgotność względna powyżej 65 % tylko przez kilka tygodni w roku | ogrzewane wnętrza |
| 2 | powyżej 85 % tylko przez kilka tygodni w roku | konstrukcje osłonięte, nieogrzewane |
| 3 | większa wilgotność | narażone na deszcz |

^ Klasy trwania obciążenia przyjmowane w programie
| Obciążenie | Klasa |
| --- | --- |
| stałe | stałe |
| składowanie, kategoria E | długotrwałe |
| pozostałe użytkowe | średniotrwałe |
| śnieg, wiatr | ustawiane w parametrach; początkowo średniotrwałe i krótkotrwałe |
| wyjątkowe | chwilowe |

Wybór klasy użytkowania ma duży wpływ: w klasie 3 współczynnik pełzania $k_{def}$ wynosi 2,0 zamiast 0,6, więc ugięcie końcowe od obciążenia stałego jest prawie dwukrotnie większe.
