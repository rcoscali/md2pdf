#!/usr/bin/env python3
"""Temoins de la neutralisation des regles horizontales `---` dans `md2pdf`.

**Le defaut.** pandoc lit un `---` seul sur sa ligne comme l'OUVERTURE d'un
bloc de metadonnees YAML, ou qu'il se trouve dans le document (extension
`yaml_metadata_block`). Le document reste du Markdown valide, et pandoc
fait l'une de deux choses :

- le contenu jusqu'au `---` suivant n'est pas du YAML : **erreur fatale**, et
  `md2pdf` rend 1 en laissant en place le PDF PRECEDENT ;
- le contenu se trouve etre du YAML valide, et pandoc l'avale **en silence**
  comme metadonnees : le contenu DISPARAIT du PDF, sans erreur.

Le remede est pose dans `md2pdf` et non dans les documents.
"""
import importlib.util
import sys
import unittest
from importlib.machinery import SourceFileLoader
from pathlib import Path

# `md2pdf` n'a PAS d'extension `.py` (c'est une commande), donc
# `spec_from_file_location` seul rend None : aucun chargeur ne se deduit du nom.
# Le chargeur est donc nomme.
_CHEMIN = Path(__file__).resolve().parents[1] / "md2pdf"
_SPEC = importlib.util.spec_from_loader(
    "md2pdf_sous_test", SourceFileLoader("md2pdf_sous_test", str(_CHEMIN)))
m2p = importlib.util.module_from_spec(_SPEC)
sys.modules["md2pdf_sous_test"] = m2p
_SPEC.loader.exec_module(m2p)


class NeutraliseLesReglesHorizontales(unittest.TestCase):

    def test_une_regle_isolee_devient_une_regle_que_pandoc_ne_lit_pas_en_YAML(self):
        texte = "# Titre\n\nprose\n\n---\n\nsuite\n"
        self.assertEqual(m2p.preprocess_horizontal_rules(texte),
                         "# Titre\n\nprose\n\n***\n\nsuite\n")

    def test_le_FRONTMATTER_DE_TETE_est_PRESERVE(self):
        """Un frontmatter YAML de tete est une metadonnee legitime du
        document. Le neutraliser le ferait apparaitre en CLAIR dans le
        corps du PDF — une regression sur chaque document tague."""
        texte = ("---\nname: un-doc\ndescription: une phrase\n---\n\n"
                 "# Titre\n\nprose\n\n---\n\nsuite\n")
        sortie = m2p.preprocess_horizontal_rules(texte)
        self.assertTrue(sortie.startswith("---\nname: un-doc"))
        self.assertIn("\n---\n\n# Titre", sortie)      # sa fermeture aussi
        self.assertIn("\n***\n", sortie)               # la regle, elle, change

    def test_un_tiret_DANS_un_bloc_de_code_nest_PAS_touche(self):
        """Un `---` au sein d'une cloture ``` est du contenu, pas une regle :
        un extrait de YAML ou de diff en porte, et le reecrire falsifierait
        l'exemple que le document donne a lire."""
        texte = ("# T\n\n```yaml\n---\nclef: valeur\n---\n```\n\nprose\n\n"
                 "---\n\nfin\n")
        sortie = m2p.preprocess_horizontal_rules(texte)
        self.assertIn("```yaml\n---\nclef: valeur\n---\n```", sortie)
        self.assertEqual(sortie.count("***"), 1)

    def test_un_SOULIGNEMENT_de_titre_nest_pas_une_regle(self):
        """`Titre\\n---` est un titre de niveau 2 en Markdown (setext), pas une
        regle : il n'est PAS precede d'une ligne vide, et le reecrire en `***`
        detruirait le titre et le sommaire avec lui."""
        texte = "# T\n\nSous-titre\n---\n\nprose\n"
        self.assertEqual(m2p.preprocess_horizontal_rules(texte), texte)

    def test_les_autres_formes_de_regle_sont_laissees_telles_quelles(self):
        texte = "# T\n\nprose\n\n***\n\nsuite\n\n___\n\nfin\n"
        self.assertEqual(m2p.preprocess_horizontal_rules(texte), texte)

    def test_une_regle_SANS_ligne_vide_avant_est_aussi_neutralisee(self):
        """pandoc exige la ligne vide pour ouvrir un bloc YAML, mais `md2pdf`
        normalise les deux : une regle est une regle, et la forme `***` rend
        identiquement. Ce qui doit etre epargne, c'est le SOULIGNEMENT de titre
        — distingue par la presence de texte sur la ligne precedente."""
        texte = "# T\n\n- liste\n\n---\nsuite\n"
        self.assertIn("***", m2p.preprocess_horizontal_rules(texte))



if __name__ == "__main__":
    unittest.main()
