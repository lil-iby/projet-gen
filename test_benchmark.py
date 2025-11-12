import os
import time
import importlib.util
from datetime import datetime
from algo_genetique import AlgorithmeGenetique
import matplotlib.pyplot as plt

def importer_module_chemin(nom_module, chemin_fichier):
    """Importe un module à partir de son chemin complet."""
    spec = importlib.util.spec_from_file_location(nom_module, chemin_fichier)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def executer_benchmark():
    # Créer le dossier de résultats s'il n'existe pas
    os.makedirs('resultats_benchmark', exist_ok=True)
    
    # Liste des fichiers de données à tester
    fichiers_donnees = [
        'donnees_test/donnees_25points.py',
        'donnees_test/donnees_50points.py',
        'donnees_test/donnees_75points.py',
        'donnees_test/donnees_100points.py',
        'donnees_test/donnees_125points.py',
        'donnees_test/donnees_150points.py',
        'donnees_test/donnees_175points.py',
        'donnees_test/donnees_200points.py',
        'donnees_test/donnees_225points.py',
        'donnees_test/donnees_250points.py',
    ]
    
    # Initialiser les listes pour stocker les résultats
    tailles = []
    temps_execution = []
    couts = []
    
    # Fichier de sortie pour les résultats détaillés
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    fichier_sortie = f'resultats_benchmark/resultats_benchmark_{timestamp}.txt'
    
    with open(fichier_sortie, 'w') as f:
        f.write("=== RÉSULTATS DU BENCHMARK ===\n")
        f.write(f"Date d'exécution: {datetime.now()}\n\n")
        
        for fichier in fichiers_donnees:
            if not os.path.exists(fichier):
                print(f"Fichier non trouvé: {fichier}")
                continue
                
            # Extraire le nombre de points du nom du fichier
            nb_points = int(fichier.split('_')[1].replace('points.py', ''))
            print(f"\n=== Traitement de {fichier} ({nb_points} points) ===")
            
            # Importer les données
            try:
                donnees = importer_module_chemin('donnees', fichier)
                
                # Vérifier que toutes les données nécessaires sont présentes
                donnees_requises = ['POINTS_LIVRAISON', 'COORDONNEES', 
                                  'FENETRES_TEMPS', 'TEMPS_SERVICE', 'PARAMETRES']
                
                for donnee in donnees_requises:
                    if not hasattr(donnees, donnee):
                        raise AttributeError(f"Donnée manquante: {donnee}")
                
                # Préparer les paramètres pour l'algorithme génétique
                parametres = donnees.PARAMETRES
                
                # Créer l'instance de l'algorithme génétique
                ag = AlgorithmeGenetique(
                    points_livraison=donnees.POINTS_LIVRAISON,
                    coordonnees=donnees.COORDONNEES,
                    fenetres_temps=donnees.FENETRES_TEMPS,
                    temps_service=donnees.TEMPS_SERVICE,
                    **parametres
                )
                
                # Exécuter l'algorithme et mesurer le temps
                debut = time.time()
                meilleure_solution, cout = ag.executer()
                duree = time.time() - debut
                
                # Enregistrer les résultats
                tailles.append(nb_points)
                temps_execution.append(duree)
                couts.append(cout)
                
                # Afficher et enregistrer les résultats
                resultat = (
                    f"\n=== Résultats pour {nb_points} points ===\n"
                    f"Durée d'exécution: {duree:.2f} secondes\n"
                    f"Coût de la meilleure solution: {cout:.2f}\n"
                    f"Meilleure solution: {meilleure_solution[:10]}...\n"
                )
                print(resultat)
                f.write(resultat)
                
            except Exception as e:
                erreur = f"Erreur lors du traitement de {fichier}: {str(e)}\n"
                print(erreur)
                f.write(erreur)
        
        # Générer un graphique des résultats
        if tailles and temps_execution and couts:
            try:
                fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 10))
                
                # Graphique du temps d'exécution
                ax1.plot(tailles, temps_execution, 'b-o')
                ax1.set_title('Temps d\'exécution en fonction du nombre de points')
                ax1.set_xlabel('Nombre de points')
                ax1.set_ylabel('Temps (secondes)')
                ax1.grid(True)
                
                # Graphique du coût
                ax2.plot(tailles, couts, 'r-o')
                ax2.set_title('Coût de la solution en fonction du nombre de points')
                ax2.set_xlabel('Nombre de points')
                ax2.set_ylabel('Coût')
                ax2.grid(True)
                
                plt.tight_layout()
                
                # Sauvegarder le graphique
                nom_graphique = f'resultats_benchmark/benchmark_{timestamp}.png'
                plt.savefig(nom_graphique)
                plt.close()
                
                print(f"\nGraphique des résultats sauvegardé sous: {nom_graphique}")
                f.write(f"\nGraphique des résultats sauvegardé sous: {nom_graphique}\n")
                
            except Exception as e:
                erreur = f"Erreur lors de la génération du graphique: {str(e)}\n"
                print(erreur)
                f.write(erreur)
    
    print(f"\n=== Benchmark terminé ===")
    print(f"Résultats détaillés enregistrés dans: {fichier_sortie}")

if __name__ == "__main__":
    executer_benchmark()
