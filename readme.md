# LSL Visualiser (Français)

LSL Visualiser est une application Android conçue pour visualiser les données provenant d'un serveur LSL (Lab Streaming
Layer). Ce projet a été réalisé dans le cadre de mon stage en informatique pour un laboratoire de recherche.

## Téléchargement

Vous pouvez télécharger l'application APK dans la section des releases de ce projet.

## Téléchargement de l'application

L'application est disponible en tant qu'APK dans les [releases](https://github.com/KyucraftV2/LSLVisualiser/releases) de
ce dépôt. Il suffit de télécharger le fichier APK et de l'installer sur un appareil Android compatible pour l'utiliser.

Notez que l'application ne permet pas de télécharger ou d'exporter les graphiques générés.

## Technologies utilisées

![Python](https://img.shields.io/badge/python-3.13-red)
![Toga](https://img.shields.io/badge/Toga-0.6-orange)
![pylsl](https://img.shields.io/badge/PyLSL-1.20-orange)
![Matplotlib](https://img.shields.io/badge/MatPlotLib-3.8-yellow)

LSL Visualiser a été développé en utilisant les technologies suivantes :

- Python 3.13
- Toga 0.6 pour l'interface utilisateur
- pylsl 1.20 pour la communication avec le serveur LSL (avec liblsl 1.17.7 sur Android)
- Matplotlib 3.8 pour la création des graphiques

## Développement

Il faut Python 3.13 : c'est la dernière version pour laquelle Matplotlib est disponible sur Android.

```
python -m venv .venv
.venv\Scripts\activate        (sous Linux ou macOS : source .venv/bin/activate)
pip install briefcase
cd appvisulsl
briefcase dev                 lancer l'application sur l'ordinateur
briefcase dev --test          lancer les tests
briefcase run android         lancer l'application sur Android
briefcase package android -p debug-apk    créer un APK
```

L'APK fonctionne sur les appareils 64 bits, à partir d'Android 7.

# LSL Visualiser (English)
LSL Visualiser is an Android application designed to visualize data from a Lab Streaming Layer (LSL) server. This project was completed as part of my computer science internship for a research laboratory.

## Download

You can download the application APK in the releases section of this project.

## Application Download

The application is available as an APK in the [releases](https://github.com/KyucraftV2/LSLVisualiser/releases) of this repository. Simply download the APK file and install it on a compatible Android device to use it.

Note that the application does not allow for downloading or exporting of the generated graphics.

## Technologies Used

![Python](https://img.shields.io/badge/python-3.13-red)
![Toga](https://img.shields.io/badge/Toga-0.6-orange)
![pylsl](https://img.shields.io/badge/PyLSL-1.20-orange)
![Matplotlib](https://img.shields.io/badge/MatPlotLib-3.8-yellow)

LSL Visualizer was developed using the following technologies:

- Python 3.13
- Toga 0.6 for the user interface
- pylsl 1.20 for communication with the LSL server (with liblsl 1.17.7 on Android)
- Matplotlib 3.8 for creating graphics

## Development

Python 3.13 is needed: it is the latest version for which Matplotlib is available on Android.

```
python -m venv .venv
.venv\Scripts\activate        (on Linux or macOS: source .venv/bin/activate)
pip install briefcase
cd appvisulsl
briefcase dev                 run the app on the computer
briefcase dev --test          run the tests
briefcase run android         run the app on Android
briefcase package android -p debug-apk    create an APK
```

The APK works on 64-bit devices, from Android 7.
