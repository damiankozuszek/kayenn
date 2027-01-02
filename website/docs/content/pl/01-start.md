=== start | Dokumentacja KAYENN | instrukcja pomoc podręcznik baza wiedzy co to jest kayenn
> Strona opisuje przeznaczenie i budowę programu, stosowane normy, przyjęte konwencje oraz układ dokumentacji.

KAYENN to pakiet do obliczeń metodą elementów skończonych dla konstruktorów. Jeden projekt mieści wszystko, co dotyczy jednej konstrukcji: obliczenia, obciążenia normowe, obciążenia własne i wydruk z całości.

![Główne okno z przypadkami projektu](main)

## Rozmieszczenie funkcji programu {#map where general}
Główne okno pokazuje listę wszystkiego, co jest w projekcie; pozostałe okna otwiera się z jego menu.

| Co chcesz zrobić | Gdzie |
| --- | --- |
| Wyznaczyć obciążenie śniegiem, wiatrem albo użytkowe według normy | {Obciążenia → Obciążenia normowe} – [Obciążenia normowe](code-loads) |
| Zsumować ciężar warstw i wyposażenia | {Obciążenia → Obciążenia własne} – [Obciążenia własne](own-loads) |
| Zamodelować i obliczyć konstrukcję | {Obliczenia} – [Okno obliczeń](calc-window) |
| Zwymiarować beton, stal albo drewno | okno obliczeń, menu {Dodatki} – [Płyty i ściany żelbetowe](rc-plates), [Pręty stalowe](steel), [Pręty drewniane](timber) |
| Podać lokalizację i strefy obciążeń | {Plik → Informacje o projekcie…} – [Lokalizacja](location) |
| Wydrukować albo edytować raport | {Plik → Drukuj…}, {Plik → Otwórz w edytorze tekstu} – [Raport](report) |

## Jak korzystać z dokumentacji {#use concept general}
Spis po lewej prowadzi od ogółu do szczegółu. Pierwsze części opisują obsługę programu, a część „Skąd się biorą wyniki” – metody, wzory i założenia, na których opiera się każda podawana wartość.

Pole wyszukiwania przyjmuje pojedyncze słowa i całe pytania, na przykład „jakie mam możliwości definiowania obciążenia śniegiem?” albo „jak liczone jest ugięcie zarysowanej płyty?”. Wyszukiwanie odbywa się w przeglądarce; wpisany tekst nie jest nigdzie wysyłany.

## Według jakich norm liczy program {#codes concept codes}
Części normowe stosują polskie wydania Eurokodów z polskimi załącznikami krajowymi (PN-EN).

| Zakres | Norma |
| --- | --- |
| Kombinacje oddziaływań | PN-EN 1990 |
| Obciążenia użytkowe | PN-EN 1991-1-1 |
| Śnieg | PN-EN 1991-1-3 |
| Wiatr | PN-EN 1991-1-4 |
| Beton, pożar betonu | PN-EN 1992-1-1, PN-EN 1992-1-2 |
| Stal, profile cienkościenne i blachownice | PN-EN 1993-1-1, 1993-1-3, 1993-1-5 |
| Drewno, pożar drewna | PN-EN 1995-1-1, PN-EN 1995-1-2 |
| Stateczność zboczy | PN-EN 1997-1 |

Obliczenia metodą elementów skończonych nie zależą od norm krajowych.

> Program jest pomocą obliczeniową. Należy sprawdzać wyniki z normą i własnym doświadczeniem; odpowiedzialność za projekt ponosi projektant. Zobacz [Sprawdzenie programu](validation) i [Czego program nie robi](limits).

## Typowy przebieg pracy {#workflow concept general}
^ Etapy pracy nad konstrukcją
| Etap | Czynność | Opis |
| --- | --- | --- |
| 1 | lokalizacja i strefy obciążeń | [Lokalizacja](location) |
| 2 | charakterystyczne obciążenia normowe i obciążenia stałe | [Obciążenia normowe](code-loads), [Obciążenia własne](own-loads) |
| 3 | geometria, materiały, podpory, siatka | [Rysowanie](drawing), [Elementy](elements), [Siatka](mesh) |
| 4 | obciążenia modelu i kombinacje | [Obciążenia](loads), [Kombinacje](combinations) |
| 5 | analiza i kontrola wyników | [Rodzaje analizy](analyses), [Wyniki](results) |
| 6 | wymiarowanie betonu, stali lub drewna | [Płyty](rc-plates), [Stal](steel), [Drewno](timber) |
| 7 | raport | [Raport](report) |

Etapy są od siebie niezależne: programu można użyć wyłącznie do wyznaczenia obciążeń normowych albo wyłącznie do obliczeń metodą elementów skończonych.

## Konwencje {#conventions ref general}
^ Jednostki i znaki stosowane w programie i w dokumentacji
| Wielkość | Konwencja |
| --- | --- |
| długość, przemieszczenie | m w modelu, mm w przekrojach i wynikach |
| siła, moment | kN, kNm; na jednostkę szerokości płyty kN/m, kNm/m |
| naprężenie, wytrzymałość | MPa; grunt i kontakt kPa |
| temperatura | °C |
| osie globalne | układ prawoskrętny, oś Z pionowa, zwrócona w górę |
| siła osiowa i naprężenie | dodatnie przy rozciąganiu |
| obciążenia | składowe wzdłuż osi globalnych, więc ciężar ma znak ujemny |
| wartości charakterystyczne i obliczeniowe | indeks k i indeks d, jak w Eurokodach |

Liczby w nawiasach kwadratowych odsyłają do bibliografii na dole strony. Wzory, rysunki i tabele są numerowane w obrębie każdej strony.

=== install | Instalacja i aktualizacje | pobieranie instalator windows macos linux wersja licencja cena darmowy
> KAYENN jest bezpłatny, ma otwarty kod i działa w Windows, macOS i Linuksie; aktualizacje znajduje i instaluje sam program.

## Instalacja programu {#install howto install}
Pakiet właściwy dla systemu operacyjnego pobiera się z [kayenn.org](/pl/) albo ze strony wydań na GitHubie; konto nie jest potrzebne.

- **Windows** – uruchomić instalator. Skojarzy też pliki `.kayenn` z programem, więc projekt otwiera się podwójnym kliknięciem.
- **macOS** – otworzyć plik `.dmg` i przenieść KAYENN do Aplikacji. Są osobne pakiety dla Apple silicon i Intela.
- **Linux** – pakiet `.deb` dla Debiana i Ubuntu albo folder `.tar.gz` dla innych dystrybucji.

Pakiety zawierają wszystko, co potrzebne, także czcionki i bazę materiałów. Do wczytywania rysunków DWG trzeba mieć dodatkowo AutoCADa albo bezpłatny ODA File Converter; DXF nie wymaga niczego.

## Aktualizacja programu {#update howto update}
Należy otworzyć {O programie} i kliknąć {Sprawdź aktualizacje}. Gdy jest nowsza wersja, {Instaluj} pobiera ją, sprawdza sumę kontrolną, zamyka program ze zwykłym pytaniem o niezapisane zmiany, instaluje i uruchamia program ponownie.

Przy włączonym {Sprawdzaj automatycznie} program szuka nowej wersji przy starcie, najwyżej raz dziennie. Kopia uruchamiana z folderu bez prawa zapisu otwiera zamiast tego stronę pobierania.

![Okno {O programie} z wersją i aktualizacjami](about)

## Położenie plików programu {#folders where files}
Ustawienia, plik skrótów, własna baza materiałów i zapamiętane wyniki są w jednym folderze:

| System | Folder |
| --- | --- |
| Windows | `%APPDATA%\KAYENN` |
| macOS | `~/Library/Application Support/KAYENN` |
| Linux | `~/.config/KAYENN` |

Nieoczekiwane błędy trafiają tam do pliku `errors.log` ; warto go dołączyć do zgłoszenia problemu.

## Połączenie z internetem {#internet concept install location}
Program działa bez internetu. Połączenie służy tylko mapie, wyszukiwaniu adresów i działek, odczytowi wysokości terenu i sprawdzaniu aktualizacji.

## Wymagania sprzętowe {#requirements ref install}
^ Wskazówki dotyczące komputera
| Składnik | Znaczenie |
| --- | --- |
| procesor | 64-bitowy; rozkład macierzy, generator siatki i symulacja opływu wykorzystują wszystkie rdzenie |
| pamięć | decyduje o największym możliwym modelu, zwłaszcza z bryłami; strop lub rama wymagają jej niewiele |
| karta graficzna | OpenGL 3.2 dla głównego silnika rysowania; bez niego dostępny jest silnik prostszy |
| dysk | wyniki przechowywane na komputerze zajmują do 2 GB |

Najbardziej wymagającym krokiem jest rozkład macierzy sztywności. W modelu z bryłami czas rośnie szybciej niż liczba niewiadomych, dlatego dwukrotne zmniejszenie elementów wydłuża go wielokrotnie.

=== first-steps | Pierwsze obliczenia | samouczek szybki start początek przykład belka
> Pełne obliczenie swobodnie podpartej belki stalowej w dziesięciu krokach wraz z kontrolą wyniku metodą ręczną.

## Obliczenie belki {#beam howto draw bar}
Przykład to belka o długości 6 m pod obciążeniem 10 kN/m; moment powinien wynieść $q L^2 / 8 = 45$ kNm, powiększone o wpływ ciężaru własnego.

1. W głównym oknie kliknąć {Obliczenia}. Otworzą się puste obliczenia w trybie {Model}.
2. Ustawić pionową płaszczyznę roboczą: {Rysowanie → Płaszczyzna robocza → Pionowa XZ}.
3. Wybrać {Rysowanie → Pręt}. Kliknąć początek układu, przesunąć kursor w prawo, wpisać `6` i nacisnąć Enter. Zakończyć klawiszem Esc.
4. Kliknąć belkę. W palecie po prawej wybrać materiał i przekrój, na przykład stal S355 i IPE 300.
5. Wybrać narzędzie {Podpora}, zaznaczyć {Przegubowa} i kliknąć oba końce belki.
6. Przejść do trybu {Obciążenia}. Dodać przypadek obciążenia, na przykład „Użytkowe”.
7. Zaznaczyć belkę i wpisać obciążenie wzdłuż osi z: −10 kN/m. Minus oznacza w dół.
8. Sprawdzić, w którym przypadku jest ciężar własny konstrukcji: jest włączony dokładnie w jednym.
9. Kliknąć {Oblicz}. Program utworzy siatkę i rozwiąże wszystkie przypadki.
10. W trybie {Wyniki} wybrać przypadek i wielkość {Pręty – moment zginający My}.

![Belka po kroku 4](step-bar) ![Podpory, krok 5](step-supports)

![Obciążenie, krok 7](step-load) ![Wynik: 45 kNm w środku](step-result)

## Co dalej {#next concept general}
Należy zapisać obliczenia w projekcie poleceniem {Plik → Dodaj do projektu}, a bieżący widok dołączyć do wydruku poleceniem {Plik → Dodaj do raportu}. Dalsze informacje zawierają strony [Model i jego elementy](elements), [Obciążenia modelu](loads) i [Wyniki](results).

Pozostałe możliwości przedstawiają [przykłady](examples).

## Kontrola ręczna {#verify concept results validation}
Dla belki swobodnie podpartej z obciążeniem równomiernym największy moment, siła poprzeczna i ugięcie wynoszą
$$M = \frac{q L^2}{8}, \quad V = \frac{q L}{2}, \quad w = \frac{5 q L^4}{384 E I} + \frac{q L^2}{8 G A_s}$$ {beam}
Drugi składnik ugięcia pochodzi od odkształceń postaciowych, które uwzględnia element prętowy.

^ Porównanie dla IPE 300, $q$ = 10 kN/m, $L$ = 6 m, $I$ = 8364 cm⁴
| Wielkość | Ze wzorów (@beam) | Program |
| --- | --- | --- |
| moment zginający | 45,0 kNm | 45,00 kNm |
| reakcja każdej podpory | 30,0 kN | 30,00 kN |
| ugięcie bez ścinania | 9,61 mm | – |
| ugięcie ze ścinaniem | 9,87 mm | 9,869 mm |

Ciężar własny profilu, 0,42 kN/m, daje w swoim przypadku obciążenia dodatkowo 1,9 kNm. Takie porównanie z prostym schematem zaleca się dla każdego nowego modelu.

=== examples | Przykłady | demo gotowe modele próbki
> Z programem przychodzi 21 gotowych projektów; każdy otwiera się jako nowy projekt, więc oryginał się nie zmienia.

## Jak otworzyć przykład {#open howto examples}
W głównym oknie należy wybrać {Plik → Przykłady} i wskazać jeden z nich. Jego obliczenia otworzą się od razu; wyniki oblicza przycisk {Oblicz}. To samo robi polecenie `EXAMPLES`.

## Co pokazują przykłady {#list ref examples}
| Przykład | Na co patrzeć |
| --- | --- |
| {Strop żelbetowy} | płyty, żebra, obciążenia użytkowe, zbrojenie |
| {Strop płaski – zbrojenie i przebicie} | płyta na słupach, przebicie, trzpienie |
| {Rama żelbetowa – zbrojenie belek i słupów} | pręty podłużne i strzemiona |
| {Tarcza żelbetowa – zarysowanie betonu} | rysy w tarczy z rzeczywistymi prętami |
| {Hala stalowa – obciążenia normowe, wymiarowanie} | śnieg i wiatr z projektu na hali, wymiarowanie stali |
| {Blachownica – wyboczenie} | wyboczenie blachownicy |
| {Wspornik stalowy – nośność graniczna} | uplastycznienie aż do zniszczenia |
| {Dach drewniany – belki na belkach, pożar} | belki oparte na belkach, drewno, pożar |
| {Siatka cięgnowa – duże przemieszczenia} | cięgna |
| {Kopuła prętowa – przeskok} | przeskok małowyniosłej kopuły |
| {Most podwieszony – etapy budowy} | etapy budowy, naciąg want |
| {Kładka – drgania własne} | częstotliwości drgań własnych |
| {Fundament – odrywanie od gruntu} | styk z tarciem i odrywaniem |
| {Pal w glinie – tarcie na pobocznicy} | poślizg pala w gruncie |
| {Skarpa z gwoździami gruntowymi} | współczynnik stateczności skarpy |
| {Zapora ziemna – filtracja wody} | filtracja ze swobodnym zwierciadłem |
| {Balkon – mostek cieplny} | przepływ ciepła |
| {Zbiornik na wodę – parcie i temperatura} | parcie wody, temperatura |
| {Wiatr na budynku (CFD)}, {Zaspy przy wyższym budynku (CFD)} | obciążenia z symulacji opływu powietrza |
| {Zestawienie obciążeń domu} | obciążenia normowe i własne bez modelu |

![{Strop żelbetowy}](ex-01) ![{Strop płaski – zbrojenie i przebicie}](ex-14) ![{Rama żelbetowa – zbrojenie belek i słupów}](ex-13) ![{Tarcza żelbetowa – zarysowanie betonu}](ex-16) ![{Hala stalowa – obciążenia normowe, wymiarowanie}](ex-11) ![{Blachownica – wyboczenie}](ex-15) ![{Wspornik stalowy – nośność graniczna}](ex-03) ![{Dach drewniany – belki na belkach, pożar}](ex-12) ![{Siatka cięgnowa – duże przemieszczenia}](ex-18) ![{Kopuła prętowa – przeskok}](ex-08) ![{Most podwieszony – etapy budowy}](ex-07) ![{Kładka – drgania własne}](ex-10) ![{Fundament – odrywanie od gruntu}](ex-09) ![{Pal w glinie – tarcie na pobocznicy}](ex-17) ![{Skarpa z gwoździami gruntowymi}](ex-04) ![{Zapora ziemna – filtracja wody}](ex-05) ![{Balkon – mostek cieplny}](ex-06) ![{Zbiornik na wodę – parcie i temperatura}](ex-19) ![{Wiatr na budynku (CFD)}](ex-02) ![{Zaspy przy wyższym budynku (CFD)}](ex-20) ![{Zestawienie obciążeń domu}](ex-21)
