=== rc-plates | Płyty i ściany żelbetowe | zbrojenie żelbet strop ściana pręty pole zbrojenia rysy ugięcie otulina wymiarowanie eurokod 2
> Potrzebne zbrojenie, szerokość rys i ugięcie stropów i ścian według PN-EN 1992-1-1, razem z prętami ułożonymi przez Ciebie.

![Potrzebne zbrojenie stropu](rc-area)

## Wymiarowanie stropu albo ściany {#design way rc}
Najpierw policz statykę z [kombinacjami](combinations). Potem:

1. Włącz {Dodatki → Zbrojenie elementów żelbetowych} i przejdź do trybu {Zbrojenie}.
2. Zaznacz płyty i kliknij {Wymiaruj zaznaczone} albo zwymiaruj wszystkie betonowe z menu {Zbrojenie}.
3. Ustaw otulinę, średnice i szerokość rys. {Więcej parametrów} pokazuje resztę; stropy i ściany mają osobne zestawy.
4. Kliknij {Przelicz zbrojenie}. Zbrojenie liczy się na nowo tylko tym przyciskiem – program mówi, gdy jest nieaktualne.
5. Obejrzyj „Sprawdzenia” w palecie: dla każdej płyty wykorzystanie zginania, rys, ugięcia, ścinania, przebicia, wyboczenia ścian, pożaru i zakotwienia. Kliknięcie prowadzi do najgorszego miejsca.

![Paleta wymiarowania ze sprawdzeniami](rc-panel)

## Odczytywanie map {#maps howto rc results}
Wybierz warstwę (dół albo góra, kierunek x albo y) i mapę: pole w cm²/m, rozstaw dla wybranej średnicy, co decyduje, szerokość rys, naprężenia. Dół to strona przeciwna do osi lokalnej z. {Odczyt} pokazuje pręty wszystkich warstw w punkcie.

![Szerokość rys na stropie](rc-cracks)

## Układanie własnych prętów {#bars howto rc}
W części z własnym zbrojeniem wybierz warstwę, średnicę i rozstaw, a potem narysuj prostokąt albo dowolny obszar lub zazbrój całą płytę. Pręty ułożone jedne na drugich sumują się. Gdzie jest ich za mało, program zostawia policzone i pokazuje, czego brakuje; {Sprawdzaj tylko ułożone pręty} liczy tylko Twoje.

Kliknij obrys obszaru, żeby go zmienić, przeciągnij narożniki albo usuń go klawiszem Delete.

![Własne pręty nad słupami](rc-own)

## Ugięcie zarysowanej płyty {#deflection way rc deflection}
Wybierz {Zbrojenie → Sprawdź ugięcie}. Program wyznacza sztywność każdego zarysowanego elementu z pełzaniem i skurczem, a z nią ugięcie całej płyty. Przęsła znajduje sam; własne narysujesz przez {Przęsło}.

![Ugięcie zarysowanego stropu](rc-deflection)

## Pożar {#fire howto rc fire}
Wybierz w parametrach wymaganą odporność. Grubość płyty i odległość osi prętów są sprawdzane z tablic PN-EN 1992-1-2.

## Ustawienia, które zmieniają ilość stali {#settings concept rc}
- uśrednianie momentów nad słupami,
- redystrybucja momentów δ,
- przesunięcie siły rozciągającej z powodu ścinania,
- zbrojenie minimalne na całej płycie i ze względu na rysy,
- haki na krawędziach.

Wszystkie wymienia strona [Parametry wymiarowania](parameters#rc). Wzory są na stronie [Płyty i ściany – metoda](algo-rc).

> Nie są sprawdzane: doprowadzenie połowy prętów przęsłowych do podpór skrajnych (9.3.1.2) i zbrojenie poprzeczne zakładów.

=== rc-punching | Przebicie, ścinanie i trzpienie | przebicie ścinanie słup strop płaski trzpień strzemię głowica obwód kontrolny
> Program sam znajduje miejsca przebicia, sprawdza je i proponuje trzpienie tam, gdzie sam beton nie wystarcza.

![Przebicie przy słupach stropu płaskiego](rc-punch)

## Sprawdzenie przebicia {#check way punching rc}
Przebicie liczy się razem ze zbrojeniem płyty; pokaże je {Zbrojenie → Przebicie}. Miejsca program znajduje w modelu: słupy, podpory punktowe, końce i naroża ścian oraz siły skupione. Każde dostaje wykorzystanie, obwody i to, co decyduje.

Podpora punktowa i siła punktowa potrzebują od Ciebie pola nacisku – kliknij miejsce i je wpisz. Głowicę nad słupem modeluje się jako grubszy fragment płyty.

## Trzpienie i strzemiona {#studs way punching shear rc}
Gdzie beton nie wystarcza, program sam układa trzpienie, o ile pozwalają na to norma i grubość płyty. Możesz zmienić średnicę, liczbę na obwodzie, liczbę obwodów i rozstaw albo wybrać strzemiona. To, co zmienisz, zostaje, a to, co usuniesz, nie wraca; {Zbrojenie → Dobierz zbrojenie na przebicie i ścinanie} proponuje wszystko od nowa.

Gdy nie wystarczą nawet najgęstsze trzpienie, komunikat podaje grubość płyty, która by wystarczyła.

![Obwody kontrolne i ułożone trzpienie](rc-studs-zoom)

## Ścinanie poza przebiciem {#shear way shear rc}
{Zbrojenie → Ścinanie poza przebiciem} pokazuje wykorzystanie nośności płyty bez strzemion i potrzebne strzemiona. Zbrojenie na ścinanie jest możliwe w płytach o grubości co najmniej 200 mm.

![Wykorzystanie na ścinanie na całym stropie](rc-shear)

## Gdy przebicie jest przekroczone {#fail howto punching trouble}
Próbuj w tej kolejności: dodaj pręty górne nad słupem (zwiększają vRd,c), ułóż trzpienie, zrób głowicę albo grubszą płytę, powiększ słup, użyj lepszego betonu. Metodę opisuje strona [Przebicie i ścinanie – metoda](algo-rc-punching).

=== rc-bars | Belki i słupy żelbetowe | belka słup pręty podłużne strzemiona ścinanie skręcanie zbrojenie żelbet
> Pręty podłużne, strzemiona, rysy i ugięcie betonowych prętów modelu według PN-EN 1992-1-1.

![Zbrojenie belki ze strzemionami](rc-bars)

## Wymiarowanie belek i słupów {#design way rcbar}
W trybie {Zbrojenie} wybierz belki i słupy zamiast płyt i ścian. Zaznacz pręty i kliknij {Wymiaruj zaznaczone}, ustaw parametry i kliknij {Przelicz zbrojenie}. Wymiarowane są betonowe przekroje prostokątne i kołowe.

Wykresy wzdłuż prętów pokazują zbrojenie potrzebne i przyjęte, wykorzystanie przekroju, strzemiona, rysy i ugięcie. {Odczyt} rysuje przekrój z prętami w wybranym miejscu.

## Całe pręty i strzemiona {#propose howto rcbar}
Program potrafi zamienić potrzebne pola na całe pręty i strefy strzemion. Przyjmij jego propozycję i zmień ją albo ułóż własne: liczbę, średnicę i odcinek belki, który wskazujesz dwoma kliknięciami ({Pręty na odcinku belki}, {Strzemiona na odcinku belki}). Pręty podłużne się sumują; strzemiona zastępują te ułożone tam wcześniej.

Zasięg zmienisz, przeciągając uchwyty na końcach odcinka albo klikając jego wymiar i wpisując nowy.

![Pręty przyjęte przez program](rc-bars-own) ![Strzemiona](rc-stirrups)

## Słupy {#columns howto rcbar}
Słup jest dzielony na kondygnacje, każda z jednym układem prętów. Podaj długość efektywną jako część wysokości kondygnacji i zaznacz kierunki, w których budynek może się przechylać; momenty drugiego rzędu działają wtedy także na końcach.

## Zalecenia, które można wyłączyć {#rules howto rcbar}
Trzy zalecenia normy („zaleca się”) są na początku włączone: odstęp ramion w poprzek szerokiej belki, rozstaw strzemion przy skręcaniu i gęstsze strzemiona przy końcach słupów. Wyłączone są wypisane w raporcie. Warunków nośności nie da się wyłączyć.

> Nie są sprawdzane: węzły, zakłady, ścinanie w styku żebra z płytą, pożar. Metodę opisuje strona [Belki i słupy – metoda](algo-rc-bars).

=== steel | Pręty stalowe | stal wymiarowanie eurokod 3 wyboczenie zwichrzenie cienkościenne zimnogięte płatew dobór przekroju
> Nośność, wyboczenie i ugięcie prętów stalowych według PN-EN 1993-1-1, a profili giętych na zimno według PN-EN 1993-1-3.

![Wykorzystanie prętów hali stalowej](steel)

## Wymiarowanie prętów stalowych {#design way steel}
Włącz {Dodatki → Wymiarowanie prętów stalowych} i przejdź do trybu {Stal}. Zaznacz pręty i kliknij {Wymiaruj zaznaczone} albo zwymiaruj wszystkie z menu. Kolory pokazują wykorzystanie; 1 to granica. Wybierz wykres: przekrój, ścinanie, stateczność, długości wyboczeniowe, klasę albo ugięcie.

{Odczyt} w punkcie podaje siły, kombinację i punkt normy, który decyduje.

![Wyniki wymiarowania prętów stalowych](steel-panel)

## Dobór lżejszego przekroju {#propose howto steel section}
{Stal → Dobierz przekrój} znajduje najlżejszy przekrój z tej samej serii, który wystarcza. Wszystkie elementy o tym samym przekroju zmieniają się razem. Ze sztywnością zmieniają się siły, więc policz jeszcze raz i sprawdź.

## Długości wyboczeniowe {#lengths concept steel buckling}
Gdy pola są puste, długości wynikają z wyboczenia całej konstrukcji, osobno dla każdej kombinacji, więc rama przechyłowa dostaje długie. Współczynnik albo długość wpisz tylko wtedy, gdy wiesz lepiej. Szczegóły: [Długości wyboczeniowe](algo-buckling#lengths).

![Długości wyboczeniowe znalezione w konstrukcji](steel-lengths)

## Zwichrzenie {#ltb howto steel}
Program znajduje miejsca trzymane z boku: podpory, dochodzące pręty, płyty. Jeśli stężeń nie ma w modelu, podaj ich rozstaw ręcznie albo zaznacz, że poszycie trzyma jeden lub oba pasy. Wybierz, czy obciążenie działa na górny pas, co jest mniej korzystne.

## Profile gięte na zimno {#cold way steel}
Ceowniki, kątowniki i zetowniki, z odgięciami i bez, są liczone z przekroju efektywnego, z wyboczeniem lokalnym i dystorsyjnym. Podaj długość docisku na podporach, żeby sprawdzić środnik pod siłami skupionymi. Współpraca płatwi z poszyciem nie jest liczona.

> Nie są sprawdzane: połączenia, otwory, siły na środniku profili walcowanych i spawanych, skręcanie skrępowane, pożar, zmęczenie. Metodę opisuje strona [Stal – metoda](algo-steel).

=== timber | Pręty drewniane | drewno klejone wymiarowanie eurokod 5 kmod pożar klasa użytkowania krokiew belka
> Nośność, wyboczenie, ugięcie z pełzaniem i pożar drewna litego i klejonego według PN-EN 1995-1-1.

![Wykorzystanie belek drewnianych](timber)

## Wymiarowanie prętów drewnianych {#design way timber}
Włącz {Dodatki → Wymiarowanie prętów drewnianych} i przejdź do trybu {Drewno}. Zaznacz pręty, wybierz klasę użytkowania i odczytaj wykorzystanie wzdłuż prętów. Wymiarowane są przekroje prostokątne i okrągłe klas C, D i GL.

Każda kombinacja jest sprawdzana także bez obciążeń krótkotrwałych, bo może zdecydować mniejszy kmod.

## Ugięcie {#deflection howto timber deflection}
Sprawdzane są dwie granice: ugięcie chwilowe i końcowe z pełzaniem. W parametrach podaje się je jako L podzielone przez liczbę.

![Ugięcie dachu drewnianego](timber-defl)

## Pożar {#fire howto timber fire}
Wybierz odporność od R 15 do R 120 i liczbę stron wystawionych na ogień. Przekrój jest zmniejszany o zwęglenie, a reszta sprawdzana dla mniejszego obciążenia w pożarze.

## Dobór przekroju {#propose howto timber section}
{Drewno → Dobierz przekrój} szuka najmniejszego wystarczającego przekroju; potem policz jeszcze raz.

> Nie są sprawdzane: połączenia, docisk w poprzek włókien na podporach, podcięcia, belki o zmiennej wysokości i zakrzywione, drgania stropów. Metodę opisuje strona [Drewno – metoda](algo-timber).
