---
title: "md2pdf — document d'exemple"
subtitle: "Texte latin, code, art ASCII et formules mathématiques"
author: "Rémi Cohen-Scali"
date: "2026-12-01"
lang: fr
---

# Introduction

Ce document sert de banc d'essai pour **md2pdf**. Il rassemble, dans un seul
fichier, tout ce que le convertisseur doit savoir rendre : du texte courant,
des tableaux, des blocs de code de plusieurs langages, de l'art ASCII très
large et très haut, des diagrammes, et des formules mathématiques.

Le corps du texte est du *lorem ipsum*, le remplissage latin traditionnel
utilisé par les imprimeurs depuis le XVIe siècle. Il n'a pas d'autre but que
de remplir la page : ce qui nous intéresse ici est le rendu, pas le propos.

Les PDF livrés à côté de ce fichier couvrent la matrice de rendu :

| Fichier | Thème de coloration | Auto layout |
|:--------|:--------------------|:------------|
| `pygments.pdf` | `pygments` | non |
| `tango.pdf` | `tango` | non |
| `zenburn.pdf` | `zenburn` | non |
| `breezedark.pdf` | `breezedark` | non |
| `pygments-auto.pdf` | `pygments` | oui |

Seul `pygments-auto.pdf` active l'auto layout. La comparaison avec
`pygments.pdf` porte sur l'arbre très large ci-dessous : sans l'option il est
écrasé en une bande de 12 mm, avec l'option il occupe la page.

Lorem ipsum dolor sit amet, consectetur adipiscing elit. Integer posuere erat
a ante venenatis dapibus posuere velit aliquet. Cras mattis consectetur purus
sit amet fermentum. Donec id elit non mi porta gravida at eget metus. Nullam
quis risus eget urna mollis ornare vel eu leo. Vivamus sagittis lacus vel augue
laoreet rutrum faucibus dolor auctor.

## Un paragraphe qui respire

Aenean lacinia bibendum nulla sed consectetur. Curabitur blandit tempus
porttitor. Etiam porta sem malesuada magna mollis euismod. Vestibulum id ligula
porta felis euismod semper. Integer posuere erat a ante venenatis dapibus
posuere velit aliquet. Maecenas faucibus mollis interdum.

Donec ullamcorper nulla non metus auctor fringilla. Maecenas sed diam eget risus
varius blandit sit amet non magna. Praesent commodo cursus magna, vel
scelerisque nisl consectetur et. Nullam id dolor id nibh ultricies vehicula ut
id elit. Duis mollis, est non commodo luctus, nisi erat porttitor ligula, eget
lacinia odio sem nec elit.

## Un tableau

| Élément | Type | Rendu par md2pdf | Rôle |
|:--------|:-----|:-----------------|:-----|
| Titre | YAML | pandoc | Métadonnées du document |
| Code | bloc délimité | pandoc + thème | Coloration syntaxique |
| Arbre | texte ASCII | graphviz | Redessiné en diagramme |
| Formule | `$…$` | MathJax | Rendu vectoriel |
| Page | HTML/CSS | WeasyPrint | Mise en page finale |

### Une liste

- Lorem ipsum dolor sit amet, consectetur adipiscing elit.
- Integer posuere erat a ante venenatis dapibus posuere velit aliquet.
  - Cras mattis consectetur purus sit amet fermentum.
  - Donec id elit non mi porta gravida at eget metus.
- Nullam quis risus eget urna mollis ornare vel eu leo.

1. Premier point numéroté.
2. Deuxième point, avec du `code en ligne` et une *emphase*.
3. Troisième point, avec un [lien](https://example.org).

### Une liste de tâches

Les cases cochées doivent se distinguer des cases vides, à l'écran comme à
l'impression : une case vide reste un carré vide, une case cochée porte une
coche visible.

- [ ] Tâche non cochée.
- [x] Tâche cochée.
- [X] Tâche cochée, écrite avec un X majuscule.
- [ ] Autre tâche non cochée, avec une phrase assez longue pour montrer que
  le texte revient bien à la ligne sous la case, et non sous la puce.
- [x] Autre tâche cochée, elle aussi sur plusieurs lignes pour vérifier que
  l'alignement de la deuxième ligne reste correct.

# Code de plusieurs sortes

## Python

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Page:
    """Une page du document rendu."""

    number: int
    width: float
    height: float

    @property
    def area(self) -> float:
        return self.width * self.height


def paginate(words: list[str], per_page: int = 300) -> list[list[str]]:
    return [words[i:i + per_page] for i in range(0, len(words), per_page)]
```

## C

```c
#include <stdio.h>
#include <stdlib.h>

/* Retourne le plus grand des deux entiers. */
static int max_int(int a, int b) {
    return a > b ? a : b;
}

int main(int argc, char **argv) {
    int best = 0;
    for (int i = 1; i < argc; i++) {
        best = max_int(best, atoi(argv[i]));
    }
    printf("%d\n", best);
    return EXIT_SUCCESS;
}
```

## Rust

```rust
use std::collections::BTreeMap;

#[derive(Debug, Default)]
struct Counter {
    counts: BTreeMap<char, usize>,
}

impl Counter {
    fn feed(&mut self, text: &str) {
        for ch in text.chars().filter(|c| c.is_alphabetic()) {
            *self.counts.entry(ch).or_insert(0) += 1;
        }
    }
}

fn main() {
    let mut counter = Counter::default();
    counter.feed("lorem ipsum dolor sit amet");
    println!("{:?}", counter);
}
```

## Shell

```bash
#!/bin/sh
set -eu

out="${1:-out}"
mkdir -p "$out"
for src in ./*.md; do
    md2pdf "$src" "$out" --highlight-style=tango
done
```

## CMake

```cmake
cmake_minimum_required(VERSION 3.20)
project(example LANGUAGES C)

add_executable(example
    src/main.c
    src/page.c
)

target_compile_options(example PRIVATE -Wall -Wextra -Werror)
target_link_libraries(example PRIVATE PkgConfig::LIBM)
```

## JSON et YAML

```json
{
  "title": "md2pdf",
  "version": "1.1.0",
  "features": ["toc", "highlight", "graphviz", "mathjax"],
  "pinned": true
}
```

```yaml
title: Document d'exemple
styles:
  highlight: tango
  math: mathjax
pages:
  numbers: true
  toc_depth: 3
```

## Un diff

```diff
--- a/src/md2pdf/cli.py
+++ b/src/md2pdf/cli.py
@@ -1,5 +1,6 @@
-HIGHLIGHT_STYLES = ("pygments", "tango")
+HIGHLIGHT_STYLES = ("pygments", "tango", "zenburn", "breezedark")
+HIGHLIGHT_DEFAULT_STYLE = "pygments"
 
 def highlight_css(style):
     """CSS des styles de coloration."""
```

## Sans étiquette de langage

Un bloc non étiqueté dont le contenu trahit le langage est deviné par md2pdf :

```
int main(void) {
    return 0;
}
```

# Art ASCII

## Très large

Le bloc ci-dessous dépasse la largeur d'une page A4. Il n'est pas replié
(`pre-wrap`) : md2pdf le redessine avec les caractères de boîte (`┌ ─ │ └ ▶ ▼`)
et réduit la police jusqu'à ce que la ligne la plus longue tienne sur une seule
ligne. La forme dessinée est conservée au caractère près, la taille du texte
non.

```text
+------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------+
|                                                               P I P E L I N E   A S C I I   A R T   -   V E R Y   W I D E                                                                |
+------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------+

  __________________      __________________      __________________      __________________      __________________      __________________      __________________      __________________     
 |      INGEST      |--->|      PARSE       |--->|    TYPECHECK     |--->|     OPTIMISE     |--->|      LOWER       |--->|       EMIT       |--->|       LINK       |--->|       PACK       |    
 |__________________|    |__________________|    |__________________|    |__________________|    |__________________|    |__________________|    |__________________|    |__________________|    

+------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------+
|                                                             end of the wide block: it is wider than any A4 page at 150 dpi                                                             |
+------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------+
```

## Très haut

Celui-ci dépasse la hauteur d'une page : il s'étale sur plusieurs pages.

```text
+------------------------------------------------------------------+
|                   T A L L   A S C I I   A R T                    |
|                this block is taller than one page                |
+------------------------------------------------------------------+
 ________________________________________________________________
|
|   +------------------------------------------------------------+
|   | layer 01  applications                                     |
|   +------------------------------------------------------------+
|        |
|        +-- primary path
|        |
|        +-- fallback path
|        |
|        v
|
|   +------------------------------------------------------------+
|   | layer 02  cli                                              |
|   +------------------------------------------------------------+
|        |
|        +-- primary path
|        |
|        +-- fallback path
|        |
|        v
|
|   +------------------------------------------------------------+
|   | layer 03  api                                              |
|   +------------------------------------------------------------+
|        |
|        +-- primary path
|        |
|        +-- fallback path
|        |
|        v
|
|   +------------------------------------------------------------+
|   | layer 04  workflow                                         |
|   +------------------------------------------------------------+
|        |
|        +-- primary path
|        |
|        +-- fallback path
|        |
|        v
|
|   +------------------------------------------------------------+
|   | layer 05  renderers                                        |
|   +------------------------------------------------------------+
|        |
|        +-- primary path
|        |
|        +-- fallback path
|        |
|        v
|
|   +------------------------------------------------------------+
|   | layer 06  layout                                           |
|   +------------------------------------------------------------+
|        |
|        +-- primary path
|        |
|        +-- fallback path
|        |
|        v
|
|   +------------------------------------------------------------+
|   | layer 07  typography                                       |
|   +------------------------------------------------------------+
|        |
|        +-- primary path
|        |
|        +-- fallback path
|        |
|        v
|
|   +------------------------------------------------------------+
|   | layer 08  resources                                        |
|   +------------------------------------------------------------+
|        |
|        +-- primary path
|        |
|        +-- fallback path
|        |
|        v
|
|   +------------------------------------------------------------+
|   | layer 09  cache                                            |
|   +------------------------------------------------------------+
|        |
|        +-- primary path
|        |
|        +-- fallback path
|        |
|        v
|
|   +------------------------------------------------------------+
|   | layer 10  transport                                        |
|   +------------------------------------------------------------+
|        |
|        +-- primary path
|        |
|        +-- fallback path
|        |
|        v
|
|   +------------------------------------------------------------+
|   | layer 11  storage                                          |
|   +------------------------------------------------------------+
|        |
|        +-- primary path
|        |
|        +-- fallback path
|        |
|        v
|
|   +------------------------------------------------------------+
|   | layer 12  kernel                                           |
|   +------------------------------------------------------------+
|        |
|        +-- primary path
|        |
|        +-- fallback path
|        |
|        v
|
|   +------------------------------------------------------------+
|   | the bottom: well past the first page                       |
|   +------------------------------------------------------------+
```

## Un arbre de répertoires

Un bloc contenant un arbre (`├──`, `└──`) est redessiné par graphviz :

```
projet/
├── src/
│   ├── main.c
│   ├── page.c
│   └── page.h
├── include/
│   └── page.h
├── tests/
│   ├── test_page.c
│   └── test_main.c
└── Makefile
```

## Un arbre très large

Douze modules frères, chacun avec ses trois sous-répertoires : dessiné de haut
en bas, le diagramme est bien plus large que la page et graphviz le réduit
jusqu'à ce qu'il tienne — 12 mm de haut, illisible. Avec `--dot-auto-layout`,
md2pdf essaie la direction opposée (`LR`), `unflatten`, et les deux ; la
variante la plus lisible l'emporte (ici 73 × 257 mm, sur toute la page). C'est
exactement le cas que l'option existe pour traiter.

Le bloc porte `tree=graph` : sans cela, un arbre dont le diagramme serait
illisible est désormais gardé en texte (`--tree auto`, le défaut), et il n'y
aurait plus rien à comparer.

```text tree=graph
compiler/
├── ingest/
│   ├── api
│   ├── impl
│   └── tests
├── parse/
│   ├── api
│   ├── impl
│   └── tests
├── analyse/
│   ├── api
│   ├── impl
│   └── tests
├── optimise/
│   ├── api
│   ├── impl
│   └── tests
├── lower/
│   ├── api
│   ├── impl
│   └── tests
├── emit/
│   ├── api
│   ├── impl
│   └── tests
├── link/
│   ├── api
│   ├── impl
│   └── tests
├── package/
│   ├── api
│   ├── impl
│   └── tests
├── driver/
│   ├── api
│   ├── impl
│   └── tests
├── cache/
│   ├── api
│   ├── impl
│   └── tests
├── telemetry/
│   ├── api
│   ├── impl
│   └── tests
└── plugins/
    ├── api
    ├── impl
    └── tests
```

## Un diagramme explicite

```dot
digraph pipeline {
    rankdir=LR;
    node [shape=box, style=rounded];
    source -> parse -> check -> emit -> link;
    check -> emit [label="ok"];
    check -> source [label="erreur", style=dashed];
}
```

## Un diagramme Mermaid

```mermaid
flowchart LR
    A[Markdown] --> B{Préprocessing}
    B -->|arbres| C[graphviz]
    B -->|code| D[coloration]
    B -->|maths| E[MathJax]
    C --> F[pandoc]
    D --> F
    E --> F
    F --> G[WeasyPrint] --> H[PDF]
```

## Des diagrammes PlantUML

Un diagramme de séquence, rendu en image vectorielle :

```plantuml
actor Auteur
participant md2pdf
participant PlantUML
participant pandoc
Auteur -> md2pdf : document.md
md2pdf -> PlantUML : bloc plantuml
PlantUML --> md2pdf : SVG
md2pdf -> pandoc : Markdown préparé
pandoc --> Auteur : document.pdf
```

Un diagramme de classes avec un thème choisi pour ce bloc :

```plantuml theme=cerulean
@startuml
class Document {
  +titre
  +convertir()
}
class Bloc {
  +langage
  +options
}
class Diagramme
class Arbre
Document "1" *-- "*" Bloc
Bloc <|-- Diagramme
Bloc <|-- Arbre
@enduml
```

# Formules mathématiques

Une formule en ligne, comme $E = mc^2$, doit rester alignée avec le texte qui
l'entoure.

## Une somme

$$
\sum_{i=1}^{n} i = \frac{n(n+1)}{2}
$$

## Une intégrale

$$
\int_{0}^{\infty} e^{-x^2}\,dx = \frac{\sqrt{\pi}}{2}
$$

## Une matrice

$$
A = \begin{pmatrix}
a_{11} & a_{12} & a_{13} \\
a_{21} & a_{22} & a_{23} \\
a_{31} & a_{32} & a_{33}
\end{pmatrix}
$$

## Une formule plus longue

$$
f(x) = \frac{1}{\sigma\sqrt{2\pi}} \exp\left(-\frac{(x-\mu)^2}{2\sigma^2}\right)
$$

## Des environnements alignés

$$
\begin{aligned}
\nabla \cdot \mathbf{E} &= \frac{\rho}{\varepsilon_0} \\
\nabla \cdot \mathbf{B} &= 0 \\
\nabla \times \mathbf{E} &= -\frac{\partial \mathbf{B}}{\partial t} \\
\nabla \times \mathbf{B} &= \mu_0\mathbf{J} + \mu_0\varepsilon_0 \frac{\partial \mathbf{E}}{\partial t}
\end{aligned}
$$

# Conclusion

Curabitur blandit tempus porttitor. Vestibulum id ligula porta felis euismod
semper. Etiam porta sem malesuada magna mollis euismod. Donec ullamcorper nulla
non metus auctor fringilla.

*Fin du document.*
