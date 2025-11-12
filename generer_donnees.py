import json
import os
from project_data import COORDONNEES, FENETRES_TEMPS, TEMPS_SERVICE

def generer_fichier_donnees(nb_points):
    # Créer les dossiers s'ils n'existent pas
    os.makedirs('donnees_test', exist_ok=True)
    
    # Générer les points à inclure
    points = ['Dépôt'] + [f'Point_{i:03d}' for i in range(1, nb_points + 1)]
    
    # Créer les données pour ce fichier
    data = {
        'POINTS_LIVRAISON': points[1:],  # Exclure le dépôt
        'COORDONNEES': {k: v for k, v in COORDONNEES.items() if k in points},
        'FENETRES_TEMPS': {k: v for k, v in FENETRES_TEMPS.items() if k in points},
        'TEMPS_SERVICE': {k: v for k, v in TEMPS_SERVICE.items() if k in points},
        'PARAMETRES': {
            'HEURE_DEPART': '08:00',
            'TAILLE_POPULATION': 2500,
            'N_GENERATIONS': 100,
            'TAUX_MUTATION': 0.2,
            'POIDS_CONTRAINTES': {
                'distance': 1.0,
                'temps': 1.5,
                'retard': 2.0,
                'attente': 0.5
            }
        }
    }
    
    # Nom du fichier
    nom_fichier = f'donnees_test/donnees_{nb_points}points.py'
    
    # Écrire le fichier
    with open(nom_fichier, 'w', encoding='utf-8') as f:
        f.write(f'"""\nDonnées de test - {nb_points} points\n"""\n\n')
        f.write('POINTS_LIVRAISON = [\n')
        for point in points[1:]:  # Exclure le dépôt
            f.write(f"    '{point}',\n")
        f.write(']\n\n')
        
        f.write('COORDONNEES = {\n')
        for point, coord in data['COORDONNEES'].items():
            f.write(f"    '{point}': {coord},\n")
        f.write('}\n\n')
        
        f.write('FENETRES_TEMPS = {\n')
        for point, fenetre in data['FENETRES_TEMPS'].items():
            f.write(f"    '{point}': {fenetre},\n")
        f.write('}\n\n')
        
        f.write('TEMPS_SERVICE = {\n')
        for point, temps in data['TEMPS_SERVICE'].items():
            f.write(f"    '{point}': {temps},\n")
        f.write('}\n\n')
        
        f.write('PARAMETRES = {\n')
        for key, value in data['PARAMETRES'].items():
            if key == 'POIDS_CONTRAINTES':
                f.write('    "POIDS_CONTRAINTES": {\n')
                for k, v in value.items():
                    f.write(f'        "{k}": {v},\n')
                f.write('    }\n')
            else:
                if isinstance(value, list):
                    f.write(f'    "{key}": [\n')
                    for item in value:
                        f.write(f'        "{item}",\n')
                    f.write('    ],\n')
                else:
                    f.write(f'    "{key}": {json.dumps(value)},\n')
        f.write('}\n')
        
    print(f'Fichier généré : {nom_fichier}')

# Générer 10 fichiers avec 25, 50, 75, ..., 250 points
for i in range(1, 11):
    nb_points = i * 25
    generer_fichier_donnees(nb_points)

print("\nTous les fichiers ont été générés dans le dossier 'donnees_test'.")
print("Vous pouvez maintenant les importer et les utiliser pour vos tests.")
