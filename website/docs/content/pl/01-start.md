=== start | Dokumentacja KAYENN | instrukcja pomoc podręcznik baza wiedzy co to jest kayenn
> Co robi program, jak jest ułożony i gdzie czego szukać w tej dokumentacji.

KAYENN to pakiet do obliczeń metodą elementów skończonych dla konstruktorów. Jeden projekt mieści wszystko, co dotyczy jednej konstrukcji: obliczenia, obciążenia normowe, obciążenia własne i wydruk z całości.

![Główne okno z przypadkami projektu](main)

## Co gdzie jest {#map where general}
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
Spis po lewej prowadzi od ogółu do szczegółu. Pierwsze części opisują, co kliknąć; część „Skąd się biorą wyniki” podaje metody, wzory i założenia – dla tych, którzy chcą wiedzieć, skąd wzięła się konkretna liczba.

Pole wyszukiwania przyjmuje pojedyncze słowa i całe pytania, na przykład „jakie mam możliwości definiowania obciążenia śniegiem?” albo „jak liczone jest ugięcie zarysowanej płyty?”. Działa w przeglądarce – to, co wpisujesz, nie jest nigdzie wysyłane.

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

Same obliczenia metodą elementów skończonych nie są związane z żadnym krajem.

> Program jest pomocą obliczeniową. Sprawdzaj wyniki z normą i własnym doświadczeniem; odpowiedzialność za projekt ponosi projektant. Zobacz [Sprawdzenie programu](validation) i [Czego program nie robi](limits).

=== install | Instalacja i aktualizacje | pobieranie instalator windows macos linux wersja licencja cena darmowy
> KAYENN jest bezpłatny, ma otwarty kod i działa w Windows, macOS i Linuksie; aktualizacje znajduje i instaluje sam program.

## Instalacja programu {#install howto install}
Pobierz pakiet dla swojego systemu z [kayenn.org](/pl/) albo ze strony wydań na GitHubie; konto nie jest potrzebne.

- **Windows** – uruchom instalator. Skojarzy też pliki `.kayenn` z programem, więc projekt otworzysz podwójnym kliknięciem.
- **macOS** – otwórz plik `.dmg` i przenieś KAYENN do Aplikacji. Są osobne pakiety dla Apple silicon i Intela.
- **Linux** – pakiet `.deb` dla Debiana i Ubuntu albo folder `.tar.gz` dla innych dystrybucji.

Pakiety zawierają wszystko, co potrzebne, także czcionki i bazę materiałów. Do wczytywania rysunków DWG trzeba mieć dodatkowo AutoCADa albo bezpłatny ODA File Converter; DXF nie wymaga niczego.

## Aktualizacja programu {#update howto update}
Otwórz {O programie} i kliknij {Sprawdź aktualizacje}. Gdy jest nowsza wersja, {Instaluj} pobiera ją, sprawdza sumę kontrolną, zamyka program ze zwykłym pytaniem o niezapisane zmiany, instaluje i uruchamia program ponownie.

Przy włączonym {Sprawdzaj automatycznie} program szuka nowej wersji przy starcie, najwyżej raz dziennie. Kopia uruchamiana z folderu bez prawa zapisu otwiera zamiast tego stronę pobierania.

![Okno {O programie} z wersją i aktualizacjami](about)

## Gdzie program trzyma swoje pliki {#folders where files}
Ustawienia, plik skrótów, własna baza materiałów i zapamiętane wyniki są w jednym folderze:

| System | Folder |
| --- | --- |
| Windows | `%APPDATA%\KAYENN` |
| macOS | `~/Library/Application Support/KAYENN` |
| Linux | `~/.config/KAYENN` |

Nieoczekiwane błędy trafiają tam do pliku `errors.log` – dołącz go, gdy zgłaszasz problem.

## Połączenie z internetem {#internet concept install location}
Program działa bez internetu. Połączenie służy tylko mapie, wyszukiwaniu adresów i działek, odczytowi wysokości terenu i sprawdzaniu aktualizacji.

=== first-steps | Pierwsze obliczenia | samouczek szybki start początek przykład belka
> Belka stalowa swobodnie podparta: od pustego okna do momentu zginającego w dziesięciu krokach.

## Obliczenie belki {#beam howto draw bar}
Przykład to belka o długości 6 m pod obciążeniem 10 kN/m; moment powinien wynieść $q L^2 / 8 = 45$ kNm i trochę więcej od ciężaru własnego.

1. W głównym oknie kliknij {Obliczenia}. Otworzą się puste obliczenia w trybie {Model}.
2. Ustaw pionową płaszczyznę roboczą: {Rysowanie → Płaszczyzna robocza → Pionowa XZ}.
3. Wybierz {Rysowanie → Pręt}. Kliknij początek układu, przesuń kursor w prawo, wpisz `6` i naciśnij Enter. Zakończ klawiszem Esc.
4. Kliknij belkę. W palecie po prawej wybierz materiał i przekrój, na przykład stal S355 i IPE 300.
5. Wybierz narzędzie {Podpora}, weź {Przegubowa} i kliknij oba końce belki.
6. Przejdź do trybu {Obciążenia}. Dodaj przypadek obciążenia, na przykład „Użytkowe”.
7. Zaznacz belkę i wpisz obciążenie wzdłuż osi z: −10 kN/m. Minus oznacza w dół.
8. Sprawdź, w którym przypadku jest ciężar własny konstrukcji: jest włączony dokładnie w jednym.
9. Kliknij {Oblicz}. Program zrobi siatkę i rozwiąże wszystkie przypadki.
10. W trybie {Wyniki} wybierz przypadek i wielkość {Pręty – moment zginający My}.

![Belka po kroku 4](step-bar) ![Podpory, krok 5](step-supports)

![Obciążenie, krok 7](step-load) ![Wynik: 45 kNm w środku](step-result)

## Co dalej {#next concept general}
Zapisz obliczenia w projekcie poleceniem {Plik → Dodaj do projektu}, a bieżący widok dołącz do wydruku poleceniem {Plik → Dodaj do raportu}. Potem przeczytaj [Model i jego elementy](elements), [Obciążenia modelu](loads) i [Wyniki](results).

Resztę możliwości najszybciej zobaczysz, otwierając jeden z [przykładów](examples).

=== examples | Przykłady | demo gotowe modele próbki
> Z programem przychodzi 21 gotowych projektów; każdy otwiera się jako nowy projekt, więc oryginał się nie zmienia.

## Jak otworzyć przykład {#open howto examples}
W głównym oknie wybierz {Plik → Przykłady} i wskaż jeden z nich. Jego obliczenia otworzą się od razu; kliknij {Oblicz}, żeby dostać wyniki. To samo robi polecenie `EXAMPLES`.

## Co pokazują przykłady {#list ref examples}
| Przykład | Na co patrzeć |
| --- | --- |
| {Strop żelbetowy} | płyty, żebra, obciążenia użytkowe, zbrojenie |
| {Strop płaski – zbrojenie i przebicie} | płyta na słupach, przebicie, trzpienie |
| {Rama żelbetowa – zbrojenie belek i słupów} | pręty podłużne i strzemiona |
| {Tarcza żelbetowa – zarysowanie betonu} | rysy w tarczy z prawdziwymi prętami |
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
