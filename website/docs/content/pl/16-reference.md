=== commands | Polecenia | konsola polecenie lista składnia słowo kluczowe wszystkie
> Każde polecenie programu razem z argumentami.

Wpisz polecenie w wierszu w lewym dolnym rogu dowolnego okna. Bez argumentów program pyta o nie po kolei. Nazwy i słowa kluczowe są takie same w obu językach; używanie konsoli opisuje strona [Konsola](console).

@@commands

=== shortcuts | Skróty klawiaturowe | klawisze klawiatura skrót ctrl mysz lista
> Klawisze, mysz i plik, w którym można zmienić skróty.

## Domyślne skróty {#list ref shortcuts}
@@shortcuts

## Zmiana skrótu {#change howto shortcuts options}
Wybierz {Plik → Opcje…} i {Edytuj skróty klawiaturowe}. Otworzy się plik tekstowy; jeden wiersz to jeden skrót, na przykład `Ctrl+F9, *PROJECTNAME`. Zapisana zmiana działa od razu. W tym samym miejscu przywrócisz domyślne.

## Mysz w oknie obliczeń {#mouse ref shortcuts draw view3d}
| Czynność | Skutek |
| --- | --- |
| przeciąganie lewym przyciskiem | obraca model |
| przeciąganie środkowym albo Shift i lewym | przesuwa widok |
| kółko | przybliża w miejscu kursora |
| podwójne kliknięcie środkowym | pokazuje całość |
| Ctrl i przeciąganie | zaznacza prostokątem |
| prawy przycisk | menu miejsca |
| Esc | kończy narzędzie, usuwa zaznaczenie |
| Ctrl+B, F11 | paleta, pełny ekran |

## Klawisze okna formuł {#formula ref shortcuts formula}
| Klawisz | Skutek |
| --- | --- |
| `/` | ułamek |
| `\`, Ctrl+`\` | pierwiastek, pierwiastek dowolnego stopnia |
| `^`, `_` | potęga, indeks dolny |
| `'` | jednostka |
| `"` | komentarz |
| `:=` | definicja zmiennej |
| `=` | pokazuje wartość |
| Ctrl+G | litera grecka |

=== parameters | Parametry wymiarowania | parametr ustawienia otulina średnica gamma granice słowo kluczowe lista
> Wszystkie parametry wymiarowania z jednostkami i słowami używanymi w poleceniach.

## Płyty i ściany {#rc ref rc punching shear}
Polecenie `CALCREINF`. Parametry ustawia się dla zaznaczonych płyt albo dla wszystkich.

@@params rc

## Belki i słupy {#rcb ref rcbar}
Polecenie `CALCBARREINF`.

@@params rcb

## Pręty stalowe {#steel ref steel}
Polecenie `CALCSTEEL`.

@@params steel

## Pręty drewniane {#timber ref timber}
Polecenie `CALCTIMBER`.

@@params timber

=== quantities | Wielkości w wynikach | lista wyniki symbole jednostki moment siła naprężenie znaczenie
> Każda wielkość, którą można pokazać, jej jednostka i słowo dla polecenia CALCSHOW.

## Przemieszczenia {#disp ref results}
@@quants disp

## Płyty {#shell ref results plate}
@@quants shell

Indeks momentu to kierunek rozciąganych włókien: mx wymaga prętów wzdłuż x.

## Pręty {#beam ref results bar}
@@quants beam bstate

## Bryły {#solid ref results solid}
@@quants solid

## Reakcje {#react ref results reaction}
@@quants react

## Kontakt, poślizg i rysy {#joint ref results contact bond crack}
@@quants touch slip crack

## Ciepło i woda {#field ref results heat water}
@@quants field

## Mapy wymiarowania {#maps ref results rc rcbar steel timber}
@@maps rc rcb steel timber

=== files | Pliki i foldery | plik format kayenn ustawienia folder kopia zapasowa przeniesienie inny komputer
> Gdzie program trzyma projekty, ustawienia i wyniki.

## Plik projektu {#project ref files}
Projekt to jeden plik `.kayenn` w tekstowym formacie JSON. Zawiera przypadki, lokalizację, modele z obciążeniami i wpisy raportu. Wyników obliczeń w nim nie ma; na innym komputerze powstają od nowa.

## Twoje ustawienia {#settings ref files options}
| System | Folder |
| --- | --- |
| Windows | `%APPDATA%\KAYENN` |
| macOS | `~/Library/Application Support/KAYENN` |
| Linux | `~/.config/KAYENN` |

| Plik | Zawartość |
| --- | --- |
| `settings.json` | opcje, ostatnio używane przypadki, historia poleceń |
| `shortcuts.txt` | skróty klawiaturowe |
| `materials_pl.txt` | Twoja kopia bazy materiałów |
| `fem_cache` | wyniki obliczeń, do 2 GB; najstarsze znikają pierwsze |
| `map_cache` | obrazy mapy |
| `errors.log` | nieoczekiwane błędy |

## Przeniesienie na inny komputer {#move howto files install}
Skopiuj pliki `.kayenn`. Żeby zabrać też własne materiały i skróty, skopiuj `materials_pl.txt` i `shortcuts.txt`.

=== faq | Pytania i odpowiedzi | faq problem pomoc dlaczego nie działa błąd dziwny wynik
> Krótkie odpowiedzi na to, o co użytkownicy pytają najczęściej.

## Czy obciążenia są charakterystyczne, czy obliczeniowe? {#char concept codes combo}
Zawsze charakterystyczne: bez współczynników częściowych i bez ψ, dla śniegu, wiatru, obciążeń użytkowych i własnych. Współczynniki dochodzą dopiero w [kombinacjach](combinations) w oknie obliczeń.

## Dlaczego moment nad słupem jest tak duży? {#peak concept results plate mesh trouble}
Podpora w punkcie daje w teorii moment nieskończony, więc gęstsza siatka daje większą wartość. Korzystaj ze zbrojenia, które bierze wartość z lica słupa uśrednioną na pasmie, a nie ze szczytu mapy.

## Dlaczego suma reakcji różni się od obliczeń ręcznych? {#sum howto reaction trouble}
Sprawdź, czy ciężar własny jest włączony, czy kombinacja ma współczynniki częściowe i czy obciążenie jest na powierzchnię połaci, czy rzutu. Pokaż jeden przypadek zamiast kombinacji.

## Dlaczego dwa elementy nie pracują razem? {#apart howto trouble mesh draw}
Muszą się stykać. Pokaż siatkę: połączone elementy mają wspólne węzły. Pręt obok płyty, ale nie w niej, nie jest połączony. Części z kontaktem i pręty z przegubem są rozdzielone celowo.

## Dlaczego nie mogę wybrać wielkości z listy? {#missing howto results trouble}
Lista pokazuje tylko to, co wynik zawiera. Odkształcenie plastyczne wymaga materiału, który się uplastycznia, szerokość rys – zarysowania, a mapy zbrojenia są w trybie {Zbrojenie}.

## Zbrojenie nie zmieniło się po poprawce {#stale howto rc trouble}
Kliknij {Przelicz zbrojenie}. Wymiarowanie płyt powtarza się tylko na żądanie, żeby nie spowalniać pracy.

## Obliczenia trwają bardzo długo {#slow howto analysis trouble mesh}
Najwięcej kosztują bryły i opcje nieliniowe. Użyj rzadszej siatki z dala od ważnego miejsca, licz tylko wybraną kombinację, a zarysowanie i duże przemieszczenia włącz na końcu.

## Czy program wysyła gdzieś moje dane? {#privacy concept general}
Nie. Obliczenia odbywają się na Twoim komputerze. Program pyta internet tylko o mapę, wyszukiwany adres albo działkę, wysokość terenu i informację o nowej wersji.

## Czy program jest darmowy? {#free concept general install}
Tak, także do pracy zarobkowej. Nie ma wersji płatnej, konta ani klucza licencyjnego; kod źródłowy jest publiczny na licencji MIT.

## Jak zgłosić błąd? {#report howto general trouble}
Otwórz [Issues na GitHubie](https://github.com/damiankozuszek/kayenn/issues) i opisz, co zrobiłeś i czego się spodziewałeś. Najbardziej pomaga plik projektu; najpierw usuń z niego poufne dane.
