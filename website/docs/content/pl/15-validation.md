=== validation | Sprawdzenie programu | walidacja weryfikacja dokładność porównanie obliczenia ręczne test poprawność błąd tolerancja
> Wyniki programu porównuje się z niezależnymi obliczeniami innymi metodami. Tolerancje i wszystkie różnice są publikowane.

## Sposób sprawdzenia {#how concept validation}
Każdy przykład policzono dwa razy: programem i osobnym skryptem, który używa innej metody – równania trzech momentów, szeregów, twierdzeń o nośności granicznej, przekształcenia konforemnego albo wzorów normy zapisanych od początku. Tolerancję ustalono przed porównaniem. Gdy różnica wychodziła większa, szukano przyczyny; tak znaleziono i poprawiono dwa błędy programu.

## Elementy skończone i wymiarowanie {#fem ref validation}
48 przykładów i 148 porównań. W tabeli dla każdego przykładu podano porównanie najbliższe swojej tolerancji.

@@validation

## Gdzie wynik przekracza tolerancję {#beyond limit validation cfd wind}
Trzy porównania, wszystkie dotyczą wiatru z symulacji wobec normy, przy zwykłej dokładności:

- budynek sześcienny – 10,95 % przy granicy 8 %,
- budynek wysoki – 10,64 % przy granicy 8 %,
- pojedynczy słup – 13,21 % przy granicy 10 %.

Wyniki te pozostawiono w tabeli bez zmian. Dokładność sił z symulacji wiatru należy oceniać na około 10–15 %; w obliczeniach miarodajnych zaleca się gęstszą siatkę.

## Obciążenia normowe {#codes ref validation codes snow wind imposed}
Śnieg, wiatr i obciążenia użytkowe porównano z osobnymi skryptami napisanymi na podstawie tekstu norm: 635 porównań, wszystkie w tolerancji. Tablice i wykresy zapisane w programie porównano też z normami wiersz po wierszu.

## Powtórzenie obliczeń {#repeat howto validation}
Skrypty, wyniki i pełne dokumenty są w folderze `validation` [publicznego repozytorium](https://github.com/damiankozuszek/kayenn/tree/main/validation).

## Zakres wniosków {#meaning concept validation}
Zgodność w przykładach potwierdza, że w zbadanym zakresie równania są poprawnie sformułowane i rozwiązane. Nie potwierdza, że konkretny model odpowiada konstrukcji ani że wybrana metoda jest właściwa dla zagadnienia. Dlatego każdy nowy rodzaj konstrukcji wymaga własnej kontroli: uproszczonego schematu, przypadku granicznego o znanym rozwiązaniu lub drugiego programu.

^ Poziomy weryfikacji
| Pytanie | Kto na nie odpowiada |
| --- | --- |
| czy równania są poprawnie rozwiązane? | dokumenty z tej strony |
| czy siatka jest wystarczająco gęsta? | użytkownik – [oszacowanie błędu](mesh#study) |
| czy model odpowiada konstrukcji? | projektant |
| czy obciążenia i wymagania są kompletne? | projektant |

=== limits | Czego program nie obejmuje | ograniczenia zakres brak nie sprawdza nieobsługiwane założenia odpowiedzialność
> Strona zestawia zjawiska i sprawdzenia pozostające poza zakresem programu, a tym samym należące do zadań projektanta.

## Obciążenia normowe {#codes limit codes snow wind imposed}
- Nie ma wpływu sąsiednich budynków (4.3.4), interferencji ani wzbudzania wirowego.
- Nie ma śniegu na innych uskokach niż opisane ani zasp w koszach według B2, które wyłącza załącznik krajowy.
- Nie ma mostów, rusztowań, obciążeń ruchem ani odpowiedzi dynamicznej lekkich wież.
- Procedura 2 (Załącznik C) i wykresy Załącznika D normy wiatrowej nie są używane.

## Model {#model limit calc bar plate solid}
- Skręcanie prętów jest swobodne; spaczenia i bimomentu program nie śledzi.
- Materiały są izotropowe; drewno i mur jako materiał płyt mają jednakową sztywność w obu kierunkach.
- Płyta ma stałą grubość w obrębie jednego elementu.

## Analizy {#analyses limit analysis plastic stages large}
- Nie ma dynamiki w czasie ani spektrum odpowiedzi dla trzęsień ziemi; są tylko częstotliwości drgań własnych.
- W etapach budowy nie ma pełzania, skurczu i konsolidacji (pełzanie i skurcz są uwzględnione w ugięciu betonu).
- Dużych przemieszczeń nie można łączyć z kontaktem, poślizgiem ani zarysowaniem.
- W obliczeniach z zarysowaniem beton się nie miażdży.

## Wymiarowanie {#design limit rc rcbar steel timber}
- Połączenia nie są wymiarowane: ani stalowe, ani drewniane, ani betonowe.
- Nie ma zmęczenia; pożar tylko dla płyt i ścian żelbetowych (tablice) oraz drewna.
- Nie ma wymiarowania konstrukcji murowych i aluminiowych ani betonu sprężonego.
- Tylko pierwsza generacja Eurokodów z polskimi załącznikami krajowymi.

Każda strona o wymiarowaniu kończy się własną listą zagadnień nieobjętych sprawdzeniem.

## Odpowiedzialność {#who concept general}
Program liczy to, co zapisano w modelu. Wybór modelu, obciążeń i punktów normy należy do projektanta, podobnie jak kontrola wyników.
