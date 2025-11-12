"""
optimiseur_tournees.py
Programme d'optimisation de tournées avec contraintes horaires et gestion du trafic.
"""

import os
import sys
import random
from datetime import datetime
import folium
import requests
from typing import Dict, List, Tuple
import tkinter as tk
from tkinter import ttk, messagebox
import webbrowser

# Ajouter le répertoire actuel au PYTHON PATH pour pouvoir importer project_data.py
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.append(current_dir)

# =============================================
# IMPORT DES DONNÉES
# =============================================

try:
    from project_data import COORDONNEES, FENETRES_TEMPS
    
    # Vérification des données importées
    if not COORDONNEES or not FENETRES_TEMPS:
        raise ImportError("Les données de base sont vides dans project_data.py")
        
except ImportError as e:
    print(f"Erreur lors du chargement des données: {e}")
    print("Assurez-vous que le fichier project_data.py est présent dans le même répertoire.")
    sys.exit(1)

# =============================================
# FONCTIONS DE CALCUL
# =============================================

def calculer_distance(coord1: Tuple[float, float], coord2: Tuple[float, float]) -> float:
    """Calcule la distance en kilomètres entre deux coordonnées GPS."""
    from math import radians, sin, cos, sqrt, atan2
    
    lat1, lon1 = coord1
    lat2, lon2 = coord2
    
    # Rayon de la Terre en km
    R = 6371.0
    
    # Conversion en radians
    lat1, lon1, lat2, lon2 = map(radians, [lat1, lon1, lat2, lon2])
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    
    # Formule de haversine
    a = sin(dlat/2)**2 + cos(lat1) * cos(lat2) * sin(dlon/2)**2
    c = 2 * atan2(sqrt(a), sqrt(1-a))
    distance = R * c
    
    return distance

def formater_duree(minutes: float) -> str:
    """
    Formate une durée en minutes en chaîne lisible (heures et minutes).
    
    Args:
        minutes: durée en minutes
        
    Returns:
        Chaîne formatée (ex: "2h15" ou "45 min")
    """
    if minutes < 60:
        return f"{int(round(minutes))} min"
    else:
        heures = int(minutes // 60)
        minutes_restantes = int(round(minutes % 60))
        if minutes_restantes == 0:
            return f"{heures}h"
        else:
            return f"{heures}h{minutes_restantes:02d}"

def est_heure_pointe(minutes_depart: int) -> bool:
    """
    Détermine si l'heure de départ est une heure de pointe.
    
    Args:
        minutes_depart: minutes depuis minuit
        
    Returns:
        bool: True si c'est l'heure de pointe, False sinon
    """
    # Heures de pointe: 7h-10h et 17h-19h (en minutes depuis minuit)
    heure_pointe1_debut = 7 * 60   # 07:00
    heure_pointe1_fin = 10 * 60    # 10:00
    heure_pointe2_debut = 17 * 60  # 17:00
    heure_pointe2_fin = 19 * 60    # 19:00
    
    return ((heure_pointe1_debut <= minutes_depart < heure_pointe1_fin) or 
            (heure_pointe2_debut <= minutes_depart < heure_pointe2_fin))

def calculer_temps_trajet(distance_km: float, minutes_depart: int) -> float:
    """
    Calcule le temps de trajet en minutes en tenant compte du trafic.
    Vitesse moyenne: 30 km/h en heure de pointe, 50 km/h sinon.
    """
    if est_heure_pointe(minutes_depart):
        return (distance_km / 30) * 60  # 30 km/h en heure de pointe
    return (distance_km / 50) * 60  # 50 km/h hors heure de pointe

def calculer_cout_route(route: List[str], heure_depot: int = 480) -> Dict:
    """
    Calcule le coût d'une route avec gestion des fenêtres de temps.
    Retourne un dictionnaire avec le coût total, les retards, etc.
    """
    temps_actuel = heure_depot  # Heure de départ du dépôt
    temps_trajet_total = 0
    temps_attente_total = 0
    retard_total = 0
    details_par_point = []
    
    # Vérifier si le dépôt est bien le point de départ et d'arrivée
    if route[0] != "Dépôt" or route[-1] != "Dépôt":
        return {
            "cout_total": float('inf'),
            "temps_trajet": 0,
            "temps_attente": 0,
            "retard_total": float('inf'),
            "valide": False,
            "details_par_point": []
        }
    
    for i in range(len(route) - 1):
        depart = route[i]
        arrivee = route[i+1]
        
        # Calcul du temps de trajet
        distance = calculer_distance(COORDONNEES[depart], COORDONNEES[arrivee])
        temps_trajet = calculer_temps_trajet(distance, temps_actuel)
        temps_trajet_total += temps_trajet
        
        # Heure d'arrivée au point suivant
        temps_arrivee = temps_actuel + temps_trajet
        
        # Vérification de la fenêtre de temps
        fenetre_debut, fenetre_fin = FENETRES_TEMPS[arrivee]
        attente = max(0, fenetre_debut - temps_arrivee)
        retard = max(0, temps_arrivee - fenetre_fin)
        
        # Mise à jour des totaux
        temps_attente_total += attente
        retard_total += retard
        
        # Mise à jour du temps actuel pour le prochain trajet
        temps_actuel = max(temps_arrivee, fenetre_debut)  # On attend si nécessaire
        
        # Stockage des détails
        details_par_point.append({
            "depart": depart,
            "arrivee": arrivee,
            "distance": distance,
            "temps_trajet": temps_trajet,
            "heure_arrivee": temps_arrivee,
            "fenetre": (fenetre_debut, fenetre_fin),
            "attente": attente,
            "retard": retard,
            "statut": "À l'heure" if retard == 0 else f"En retard de {retard:.1f} min"
        })
    
    # Le coût total est la somme du temps de trajet, du temps d'attente et des retards
    cout_total = temps_trajet_total + temps_attente_total + (retard_total * 10)  # Pénalité pour les retards
    
    return {
        "cout_total": cout_total,
        "temps_trajet": temps_trajet_total,
        "temps_attente": temps_attente_total,
        "retard_total": retard_total,
        "valide": True,
        "details_par_point": details_par_point
    }

def generer_population_aleatoire(taille_population: int, sommets: List[str]) -> List[List[str]]:
    """Génère une population aléatoire de routes."""
    population = []
    sommets_intermediaires = [s for s in sommets if s != "Dépôt"]
    
    for _ in range(taille_population):
        route = ["Dépôt"]  # Commence toujours par le dépôt
        route.extend(random.sample(sommets_intermediaires, len(sommets_intermediaires)))
        route.append("Dépôt")  # Termine toujours par le dépôt
        population.append(route)
    
    return population

def croisement(parent1: List[str], parent2: List[str]) -> List[str]:
    """Effectue un croisement entre deux routes pour en créer une nouvelle."""
    # Points de croisement (on évite le premier et le dernier élément qui sont le dépôt)
    points = sorted(random.sample(range(1, len(parent1)-1), 2))
    start, end = points[0], points[1]
    
    # Création de l'enfant
    enfant = [None] * len(parent1)
    enfant[0] = enfant[-1] = "Dépôt"  # Dépôt au début et à la fin
    
    # Copie du segment du parent1
    segment = parent1[start:end+1]
    enfant[start:end+1] = segment
    
    # Remplissage avec les éléments manquants dans l'ordre du parent2
    index = 1
    for ville in parent2[1:-1]:  # On ignore le dépôt au début et à la fin
        if ville not in segment:
            while index < len(enfant) - 1 and enfant[index] is not None:
                index += 1
            if index < len(enfant) - 1:
                enfant[index] = ville
                index += 1
    
    # S'assurer qu'il n'y a pas de None
    enfant = [ville for ville in enfant if ville is not None]
    
    # Vérifier que toutes les villes sont présentes
    sommets_requis = set(COORDONNEES.keys())
    sommets_presents = set(enfant)
    
    # Ajouter les sommets manquants
    for sommet in sommets_requis - sommets_presents:
        if sommet != "Dépôt":
            # Insérer à une position aléatoire (mais pas au début ni à la fin)
            pos = random.randint(1, len(enfant)-1)
            enfant.insert(pos, sommet)
    
    # S'assurer que le dépôt est bien au début et à la fin
    if enfant[0] != "Dépôt":
        enfant.insert(0, "Dépôt")
    if enfant[-1] != "Dépôt":
        enfant.append("Dépôt")
    
    return enfant

def mutation(route: List[str], taux_mutation: float = 0.1) -> List[str]:
    """Effectue une mutation sur une route avec une certaine probabilité."""
    if random.random() > taux_mutation:
        return route.copy()
    
    route_mutee = route.copy()
    
    # Choisir un type de mutation aléatoire
    mutation_type = random.choice(["swap", "inversion", "insertion"])
    
    if len(route_mutee) <= 3:  # Pas assez d'éléments pour muter
        return route_mutee
    
    # Indices valides pour la mutation (hors dépôts)
    indices_valides = [i for i in range(1, len(route_mutee)-1)]
    
    if mutation_type == "swap" and len(indices_valides) >= 2:
        # Échange deux villes aléatoires
        i, j = random.sample(indices_valides, 2)
        route_mutee[i], route_mutee[j] = route_mutee[j], route_mutee[i]
    
    elif mutation_type == "inversion" and len(indices_valides) >= 2:
        # Inverse une sous-séquence aléatoire
        i, j = sorted(random.sample(indices_valides, 2))
        route_mutee[i:j+1] = reversed(route_mutee[i:j+1])
    
    elif mutation_type == "insertion" and len(indices_valides) >= 2:
        # Déplace une ville à une autre position
        i, j = random.sample(indices_valides, 2)
        ville = route_mutee.pop(i)
        route_mutee.insert(j, ville)
    
    return route_mutee

def selection_tournoi(population: List[List[str]], scores: List[float], k: int = 3) -> List[str]:
    """Sélectionne un individu par tournoi."""
    indices = random.sample(range(len(population)), k)
    candidats = [(scores[i], i) for i in indices]
    return population[min(candidats)[1]]

def algorithme_genetique(heure_depart: int = 480, taille_population: int = 50, 
                        n_generations: int = 100, taux_mutation: float = 0.2) -> Dict:
    """
    Algorithme génétique pour résoudre le problème de tournée avec contraintes horaires.
    
    Args:
        heure_depart: Heure de départ en minutes depuis minuit
        taille_population: Nombre d'individus dans la population
        n_generations: Nombre de générations
        taux_mutation: Probabilité de mutation
    
    Returns:
        Dictionnaire contenant la meilleure route et ses métriques
    """
    sommets = list(COORDONNEES.keys())
    
    # Génération de la population initiale
    population = generer_population_aleatoire(taille_population, sommets)
    
    # Évaluation initiale
    meilleur_cout = float('inf')
    meilleure_route = None
    historique_couts = []
    
    for generation in range(n_generations):
        # Évaluation de la population
        couts = []
        for individu in population:
            resultat = calculer_cout_route(individu, heure_depart)
            couts.append(resultat["cout_total"])
            
            # Mise à jour de la meilleure solution
            if resultat["cout_total"] < meilleur_cout:
                meilleur_cout = resultat["cout_total"]
                meilleure_route = individu.copy()
                meilleur_resultat = resultat.copy()
        
        historique_couts.append(min(couts))
        
        # Sélection des parents et création de la nouvelle génération
        nouvelle_generation = []
        
        # Élitisme: on garde les meilleurs individus
        indices_tries = sorted(range(len(couts)), key=lambda i: couts[i])
        n_elites = max(1, int(taille_population * 0.1))  # 10% d'élites
        for i in range(n_elites):
            nouvelle_generation.append(population[indices_tries[i]].copy())
        
        # Remplissage du reste de la population
        while len(nouvelle_generation) < taille_population:
            # Sélection des parents
            parent1 = selection_tournoi(population, couts)
            parent2 = selection_tournoi(population, couts)
            
            # Croisement
            enfant = croisement(parent1, parent2)
            
            # Mutation
            enfant = mutation(enfant, taux_mutation)
            
            # Ajout à la nouvelle génération
            if len(nouvelle_generation) < taille_population:
                nouvelle_generation.append(enfant)
        
        population = nouvelle_generation
    
    # Retourner la meilleure solution trouvée
    if meilleure_route is not None:
        return meilleur_resultat
    return {"cout_total": float('inf'), "temps_trajet": 0, "temps_attente": 0, 
            "retard_total": float('inf'), "valide": False, "details_par_point": []}

# =============================================
# VISUALISATION
# =============================================

def obtenir_route_reelle(coord_depart: Tuple[float, float], 
                        coord_arrivee: Tuple[float, float]) -> List[Tuple[float, float]]:
    """
    Obtient les coordonnées d'une route réelle entre deux points en utilisant l'API OSRM.
    Retourne une liste de coordonnées [lat, lon].
    """
    try:
        url = f"http://router.project-osrm.org/route/v1/driving/{coord_depart[1]},{coord_depart[0]};{coord_arrivee[1]},{coord_arrivee[0]}"
        params = {
            "overview": "full",
            "geometries": "geojson"
        }
        
        response = requests.get(url, params=params, timeout=10)
        if response.status_code == 200:
            data = response.json()
            if data.get("code") == "Ok" and "routes" in data:
                # Inverser les coordonnées (OSRM renvoie [lon, lat], Folium attend [lat, lon])
                return [[coord[1], coord[0]] for coord in data["routes"][0]["geometry"]["coordinates"]]
    
    except Exception as e:
        print(f"Erreur lors de la récupération de la route: {e}")
    
    # En cas d'erreur, retourner une ligne droite
    return [list(coord_depart), list(coord_arrivee)]

def generer_carte(route: List[str], details: List[Dict], nom_fichier: str = "carte_tournee.html", jours_travail: List[List[Dict]] = None) -> str:
    """
    Génère une carte Folium avec la route optimisée.
    
    Args:
        route: Liste des noms des points dans l'ordre de visite
        details: Liste des détails pour chaque point de la route
        nom_fichier: Nom du fichier de sortie
        jours_travail: Liste des jours de travail avec les points de livraison
    
    Returns:
        Chemin vers le fichier HTML généré
    """
    if not route or not details:
        raise ValueError("Route ou détails invalides")
        
    # Importer les coordonnées depuis donnees.py
    from project_data import COORDONNEES
    
    # Créer une carte centrée sur Bordeaux
    carte = folium.Map(location=[44.8378, -0.5792], zoom_start=12)
    
    # Définir une palette de couleurs pour les jours
    couleurs_jours = [
        'blue', 'green', 'red', 'purple', 'orange', 
        'darkred', 'lightblue', 'pink', 'beige', 'gray',
        'black', 'lightgreen', 'darkblue', 'lightgray', 'darkgreen'
    ]
    
    # Créer un FeatureGroup pour chaque jour
    fg_jours = []
    if jours_travail and len(jours_travail) > 1:
        for i in range(len(jours_travail)):
            fg = folium.FeatureGroup(name=f'Jour {i+1}')
            fg_jours.append(fg)
            carte.add_child(fg)
    
    # Ajouter les marqueurs pour chaque point
    for i, point in enumerate(route):
        if point not in COORDONNEES:
            continue
            
        lat, lon = COORDONNEES[point]
        
        # Les détails sont maintenant dans l'ordre de la route
        detail = details[i] if i < len(details) else None
        
        # Initialiser jour_point à None par défaut
        jour_point = None
        
        # Couleur et icône en fonction du type de point
        if point == "Dépôt":
            couleur = "red"
            icone = "home"
        else:
            # Déterminer le jour du point (si disponible)
            if jours_travail:
                for j, jour in enumerate(jours_travail):
                    if any(p.get('arrivee') == point for p in jour):
                        jour_point = j
                        break
            
            if jour_point is not None and len(couleurs_jours) > jour_point:
                couleur = couleurs_jours[jour_point % len(couleurs_jours)]
            else:
                couleur = "blue"
            icone = "info-sign"
        
        # Créer le popup avec les informations
        popup_html = f"<b>{point}</b><br>"
        
        if detail:
            # Convertir les minutes en heures:minutes
            heure_arrivee = f"{int(detail.get('heure_arrivee', 0)//60):02d}:{int(detail.get('heure_arrivee', 0)%60):02d}"
            
            # Gérer la fenêtre de temps
            fenetre = ""
            if 'fenetre' in detail and isinstance(detail['fenetre'], (list, tuple)) and len(detail['fenetre']) >= 2:
                fenetre = (f"{int(detail['fenetre'][0]//60):02d}:{int(detail['fenetre'][0]%60):02d} - "
                          f"{int(detail['fenetre'][1]//60):02d}:{int(detail['fenetre'][1]%60):02d}")
            
            popup_html += f"Arrivée: {heure_arrivee}<br>"
            if fenetre:
                popup_html += f"Fenêtre: {fenetre}<br>"
            
            if 'attente' in detail:
                popup_html += f"Attente: {detail['attente']:.1f} min<br>"
            if 'retard' in detail:
                popup_html += f"Retard: {detail['retard']:.1f} min<br>"
            if 'statut' in detail:
                popup_html += f"Statut: {detail['statut']}<br>"
            
            # Afficher le jour si disponible
            if 'jour' in detail:
                popup_html += f"Jour: {detail['jour']}"
        
        # Créer le marqueur
        marqueur = folium.Marker(
            location=[lat, lon],
            popup=folium.Popup(popup_html, max_width=300),
            icon=folium.Icon(color=couleur, icon=icone, prefix='glyphicon'),
            tooltip=f"{i+1}. {point}"
        )
        
        # Ajouter le marqueur au bon groupe ou directement à la carte
        if fg_jours and jour_point is not None and jour_point < len(fg_jours):
            marqueur.add_to(fg_jours[jour_point])
        else:
            marqueur.add_to(carte)
    
    # Dessiner les routes pour chaque jour
    for i in range(len(route) - 1):
        depart = route[i]
        arrivee = route[i+1]
        
        if depart not in COORDONNEES or arrivee not in COORDONNEES:
            continue
        
        # Obtenir les coordonnées des points de départ et d'arrivée
        coord_depart = COORDONNEES[depart]
        coord_arrivee = COORDONNEES[arrivee]
        
        # Obtenir la route réelle
        coords_route = obtenir_route_reelle(coord_depart, coord_arrivee)
        
        # Déterminer la couleur en fonction du jour
        couleur = 'blue'  # Couleur par défaut
        if jours_travail and len(jours_travail) > 1:
            # Trouver à quel jour appartient ce segment
            for j, jour in enumerate(jours_travail):
                if any(p['arrivee'] == depart for p in jour):
                    couleur = couleurs_jours[j % len(couleurs_jours)]
                    break
        
        # Créer la ligne
        ligne = folium.PolyLine(
            locations=coords_route,
            color=couleur,
            weight=3,
            opacity=0.7,
            popup=f"De {depart} à {arrivee}"
        )
        
        # Ajouter la ligne au bon groupe ou directement à la carte
        if fg_jours and couleur != 'blue':
            jour_index = couleurs_jours.index(couleur) if couleur in couleurs_jours else -1
            if jour_index >= 0 and jour_index < len(fg_jours):
                ligne.add_to(fg_jours[jour_index])
        else:
            ligne.add_to(carte)
    
    # Ajouter le contrôle de calques pour les jours
    if len(fg_jours) > 1:
        folium.LayerControl().add_to(carte)
    
    # Ajouter un titre et une légende
    title_html = '''
        <h3 align="center" style="font-size:16px; margin-top:10px;">
            <b>Tournée optimisée - Bordeaux Métropole</b>
        </h3>
    '''
    carte.get_root().html.add_child(folium.Element(title_html))
    
    # Sauvegarder la carte
    carte.save(nom_fichier)
    return os.path.abspath(nom_fichier)

# =============================================
# INTERFACE UTILISATEUR
# =============================================

class ApplicationTournees(tk.Tk):
    """Interface graphique pour l'optimisation de tournées."""
    
    def __init__(self):
        super().__init__()
        
        self.title("Optimisation de Tournées - Bordeaux Métropole")
        self.geometry("900x700")
        
        # Importer les paramètres depuis le module donnees
        try:
            from project_data import (PARAMETRES, COORDONNEES, 
                              FENETRES_TEMPS, TEMPS_SERVICE, 
                              POIDS_CONTRAINTES)
        except ImportError as e:
            messagebox.showerror("Erreur", f"Impossible d'importer le module donnees: {e}")
            self.destroy()
            return
        
        # Stocker les données importées
        self.PARAMETRES = PARAMETRES
        self.COORDONNEES = COORDONNEES
        self.FENETRES_TEMPS = FENETRES_TEMPS
        self.TEMPS_SERVICE = TEMPS_SERVICE
        self.POIDS_CONTRAINTES = POIDS_CONTRAINTES
        
        # Configuration du style
        style = ttk.Style()
        style.configure("TButton", padding=6, font=('Helvetica', 10))
        style.configure("TLabel", font=('Helvetica', 10))
        
        # Cadre principal
        main_frame = ttk.Frame(self, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # Titre
        ttk.Label(
            main_frame, 
            text="Optimisation de Tournées avec Contraintes Horaires",
            font=('Helvetica', 14, 'bold')
        ).pack(pady=(0, 20))
        
        # Cadre des paramètres
        param_frame = ttk.LabelFrame(main_frame, text="Paramètres", padding="10")
        param_frame.pack(fill=tk.X, pady=5)
        
        # Affichage des paramètres fixes
        ttk.Label(param_frame, text="Heure de départ:", font=('Helvetica', 9, 'bold')).grid(row=0, column=0, sticky=tk.W, padx=5, pady=5)
        ttk.Label(param_frame, text=self.PARAMETRES["HEURE_DEPART"], font=('Helvetica', 9)).grid(row=0, column=1, sticky=tk.W, padx=5, pady=5)
        
        ttk.Label(param_frame, text="Taille population:", font=('Helvetica', 9, 'bold')).grid(row=0, column=2, sticky=tk.W, padx=5, pady=5)
        ttk.Label(param_frame, text=str(self.PARAMETRES["TAILLE_POPULATION"]), font=('Helvetica', 9)).grid(row=0, column=3, sticky=tk.W, padx=5, pady=5)
        
        ttk.Label(param_frame, text="Générations:", font=('Helvetica', 9, 'bold')).grid(row=1, column=0, sticky=tk.W, padx=5, pady=5)
        ttk.Label(param_frame, text=str(self.PARAMETRES["N_GENERATIONS"]), font=('Helvetica', 9)).grid(row=1, column=1, sticky=tk.W, padx=5, pady=5)
        
        ttk.Label(param_frame, text="Taux mutation:", font=('Helvetica', 9, 'bold')).grid(row=1, column=2, sticky=tk.W, padx=5, pady=5)
        ttk.Label(param_frame, text=str(self.PARAMETRES["TAUX_MUTATION"]), font=('Helvetica', 9)).grid(row=1, column=3, sticky=tk.W, padx=5, pady=5)
        
        # Boutons
        btn_frame = ttk.Frame(main_frame)
        btn_frame.pack(fill=tk.X, pady=10)
        
        # Bouton d'optimisation
        ttk.Button(
            btn_frame, 
            text="Optimiser la tournée", 
            command=self.optimiser_tournee,
            style="Accent.TButton"
        ).pack(side=tk.LEFT, padx=5)
        
        # Bouton d'affichage de la carte (stocké dans une variable d'instance)
        self.btn_afficher_carte = ttk.Button(
            btn_frame,
            text="Afficher la carte",
            command=self.afficher_carte,
            state=tk.DISABLED
        )
        self.btn_afficher_carte.pack(side=tk.LEFT, padx=5)
        
        # Zone de résultats
        result_frame = ttk.LabelFrame(main_frame, text="Résultats", padding="10")
        result_frame.pack(fill=tk.BOTH, expand=True, pady=(10, 0))
        
        self.result_text = tk.Text(result_frame, height=20, wrap=tk.WORD, font=('Consolas', 10))
        self.result_text.pack(fill=tk.BOTH, expand=True)
        
        # Barre de défilement
        scrollbar = ttk.Scrollbar(self.result_text)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.result_text.config(yscrollcommand=scrollbar.set)
        scrollbar.config(command=self.result_text.yview)
        
        # Variables pour stocker les résultats
        self.meilleure_route = None
        self.details_route = None
        self.chemin_carte = None
        
        # Configurer la fermeture de la fenêtre
        self.protocol("WM_DELETE_WINDOW", self.quitter_application)
    
    def afficher_message(self, message: str):
        """Affiche un message dans la zone de résultats."""
        self.result_text.insert(tk.END, message + "\n")
        self.result_text.see(tk.END)
        self.update_idletasks()
    
    def effacer_resultats(self):
        """Efface les résultats précédents."""
        self.result_text.delete(1.0, tk.END)
        self.meilleure_route = None
        self.details_route = None
        self.chemin_carte = None
    
    def optimiser_tournee(self):
        """Lance l'optimisation de la tournée."""
        try:
            # Effacer les résultats précédents
            self.effacer_resultats()
            
            # Récupérer les paramètres
            try:
                # Utilisation des paramètres fixes
                hh, mm = map(int, self.PARAMETRES["HEURE_DEPART"].split(':'))
                heure_depart_min = hh * 60 + mm
                
                # Récupérer les autres paramètres
                taille_population = self.PARAMETRES["TAILLE_POPULATION"]
                n_generations = self.PARAMETRES["N_GENERATIONS"]
                taux_mutation = self.PARAMETRES["TAUX_MUTATION"]
                
            except ValueError as e:
                self.afficher_message(f"Erreur de format des paramètres: {str(e)}")
                return
            
            # Désactiver les boutons pendant le calcul
            for widget in self.winfo_children():
                if isinstance(widget, ttk.Button) and widget != self.btn_afficher_carte:
                    widget.config(state=tk.DISABLED)
            
            # Afficher les paramètres
            self.afficher_message("=" * 80)
            self.afficher_message("OPTIMISATION DE TOURNÉE AVEC CONTRAINTES HORAIRES")
            self.afficher_message("=" * 80)
            
            # Afficher l'heure de départ formatée
            heure = heure_depart_min // 60
            minute = heure_depart_min % 60
            self.afficher_message(f"\n Heure de départ: {heure:02d}:{minute:02d}")
            
            # Afficher le nombre de points de livraison
            nb_points = len(self.PARAMETRES['POINTS_LIVRAISON'])
            self.afficher_message(f"Nombre de points de livraison: {nb_points}")
            
            # Afficher les autres paramètres
            self.afficher_message(f"Taille de la population: {self.PARAMETRES['TAILLE_POPULATION']} (5 x {nb_points} points)")
            self.afficher_message(f"Nombre de générations: {self.PARAMETRES['N_GENERATIONS']}")
            self.afficher_message(f"Taux de mutation: {self.PARAMETRES['TAUX_MUTATION']:.2f}")
            
            # Vérifier si on est en heure de pointe
            if est_heure_pointe(heure_depart_min):
                self.afficher_message("\n Attention: Heure de pointe détectée (7h-10h ou 17h-19h)")
                self.afficher_message(" Les temps de trajet seront plus longs en raison du trafic.\n")
            
            # Lancer l'optimisation
            self.afficher_message("\nLancement de l'optimisation...")
            self.update()
            
            resultat = algorithme_genetique(
                heure_depart=heure_depart_min,
                taille_population=self.PARAMETRES['TAILLE_POPULATION'],
                n_generations=self.PARAMETRES['N_GENERATIONS'],
                taux_mutation=self.PARAMETRES['TAUX_MUTATION']
            )
            
            # Afficher les résultats
            self.afficher_resultats(resultat)
            
            # Activer le bouton d'affichage de la carte
            for widget in self.winfo_children():
                if isinstance(widget, ttk.Button) and widget == self.btn_afficher_carte:
                    widget.config(state=tk.NORMAL)
            
        except Exception as e:
            messagebox.showerror("Erreur", f"Une erreur est survenue : {str(e)}")
        finally:
            # Réactiver les boutons
            for widget in self.winfo_children():
                if isinstance(widget, ttk.Button) and widget != self.btn_afficher_carte:
                    widget.config(state=tk.NORMAL)
    
    def quitter_application(self):
        """Gère la fermeture propre de l'application."""
        if messagebox.askokcancel("Quitter", "Voulez-vous vraiment quitter l'application ?"):
            self.destroy()
    
    def afficher_carte(self):
        """Ouvre la carte générée dans le navigateur par défaut."""
        try:
            if hasattr(self, 'chemin_carte') and self.chemin_carte and os.path.exists(self.chemin_carte):
                # Convertir le chemin en format URI et ouvrir dans le navigateur
                url = 'file:///' + os.path.abspath(self.chemin_carte).replace('\\', '/')
                webbrowser.open(url)
            else:
                messagebox.showwarning("Carte non disponible", 
                                     "Aucune carte n'a été générée. Veuillez d'abord optimiser une tournée.")
        except Exception as e:
            messagebox.showerror("Erreur", f"Impossible d'ouvrir la carte : {str(e)}")
            
            # Afficher des informations de débogage dans la console
            print(f"Erreur lors de l'ouverture de la carte : {str(e)}")
            if hasattr(self, 'chemin_carte'):
                print(f"Chemin de la carte : {self.chemin_carte}")
                print(f"Le fichier existe : {os.path.exists(self.chemin_carte) if hasattr(self, 'chemin_carte') else 'Non défini'}")
    
    def afficher_resultats(self, resultat: Dict):
        """Affiche les résultats de l'optimisation."""
        if not resultat or "details_par_point" not in resultat or not resultat["details_par_point"]:
            self.afficher_message("\nAucune solution valide n'a été trouvée. Essayez d'augmenter le nombre de générations ou la taille de la population.")
            self.btn_afficher_carte.config(state=tk.DISABLED)
            return
            
        # Stocker les résultats pour un affichage ultérieur
        self.meilleure_route = ["Dépôt"] + [d["arrivee"] for d in resultat["details_par_point"]]
        self.details_route = resultat["details_par_point"]
        
        # Afficher le résumé
        self.afficher_message("\n" + "=" * 80)
        self.afficher_message("RÉSULTATS DE L'OPTIMISATION")
        self.afficher_message("=" * 80)
        
        # Statistiques générales
        self.afficher_message(f"\nPoints de livraison: {len(resultat['details_par_point'])} / {len(self.COORDONNEES) - 1}")
        self.afficher_message(f"Temps total: {resultat['temps_trajet']/60:.1f} heures")
        self.afficher_message(f"Temps d'attente total: {resultat['temps_attente']:.1f} minutes")
        self.afficher_message(f"Retard total: {resultat['retard_total']:.1f} minutes")
        
        # Calculer les points en avance/à l'heure/en retard
        points_a_l_heure = sum(1 for d in resultat["details_par_point"] if d.get('retard', 0) <= 0)
        points_en_retard = len(resultat["details_par_point"]) - points_a_l_heure
        
        self.afficher_message(f"\nPoints livrés à l'heure: {points_a_l_heure}")
        self.afficher_message(f"Points en retard: {points_en_retard}")
        
        # Afficher un échantillon des points (début, milieu, fin)
        if len(resultat["details_par_point"]) > 10:
            self.afficher_message("\n" + "-" * 80)
            self.afficher_message("ÉCHANTILLON DE LA TOURNÉE (début, milieu, fin)")
            self.afficher_message("-" * 80)
            
            # Afficher les 3 premiers points
            for i in range(min(3, len(resultat["details_par_point"]))):
                self._afficher_point_details(resultat["details_par_point"][i], i+1)
            
            # Afficher 2 points du milieu si suffisamment de points
            if len(resultat["details_par_point"]) > 6:
                mid = len(resultat["details_par_point"]) // 2
                self.afficher_message("\n...")
                for i in range(mid-1, mid+1):
                    self._afficher_point_details(resultat["details_par_point"][i], i+1)
            
            # Afficher les 3 derniers points
            if len(resultat["details_par_point"]) > 3:
                self.afficher_message("\n...")
                for i in range(-3, 0):
                    self._afficher_point_details(resultat["details_par_point"][i], len(resultat["details_par_point"]) + i + 1)
        else:
            # Afficher tous les points si peu nombreux
            self.afficher_message("\n" + "-" * 80)
            self.afficher_message("DÉTAIL DE LA TOURNÉE")
            self.afficher_message("-" * 80)
            
            for i, detail in enumerate(resultat["details_par_point"], 1):
                self._afficher_point_details(detail, i)
        
        # Vérifier l'heure de retour
        heure_retour = resultat["details_par_point"][-1]["heure_arrivee"] if resultat["details_par_point"] else 0
        if heure_retour > 1200:  # 20h = 1200 minutes
            retard_retour = heure_retour - 1200
            retard_format = formater_duree(retard_retour)
            self.afficher_message(f"\n\nATTENTION: Retour au dépôt avec {retard_format} de retard sur l'horaire de 20h.")
        else:
            temps_restant = 1200 - heure_retour
            temps_restant_format = formater_duree(temps_restant)
            self.afficher_message(f"\n\nRetour au dépôt à {int(heure_retour//60):02d}:{int(heure_retour%60):02d} (reste {temps_restant_format} avant 20h).")
        
        # Générer la carte
        self._generer_carte_tournee(resultat)
    
    def _afficher_point_details(self, detail: Dict, numero: int):
        """Affiche les détails d'un point de la tournée."""
        arrivee = detail["arrivee"]
        heure_arrivee = f"{int(detail['heure_arrivee']//60):02d}:{int(detail['heure_arrivee']%60):02d}"
        fenetre = f"{int(detail['fenetre'][0]//60):02d}:{int(detail['fenetre'][0]%60):02d} - {int(detail['fenetre'][1]//60):02d}:{int(detail['fenetre'][1]%60):02d}"
        
        self.afficher_message(f"\n{numero}. {arrivee}")
        self.afficher_message(f"   Heure d'arrivée: {heure_arrivee}")
        self.afficher_message(f"   Fenêtre de temps: {fenetre}")
        
        if 'distance' in detail:
            self.afficher_message(f"   Distance: {detail['distance']:.2f} km")
        if 'temps_trajet' in detail:
            self.afficher_message(f"   Temps de trajet: {detail['temps_trajet']:.1f} min")
        
        if detail.get('attente', 0) > 0:
            self.afficher_message(f"   Attente: {detail['attente']:.1f} min")
        
        retard = detail.get('retard', 0)
        if retard > 0:
            retard_format = formater_duree(retard)
            self.afficher_message(f"   Retard: {retard_format}")
        
        statut = "À l'heure" if retard <= 0 else f"En retard de {formater_duree(retard)}"
        self.afficher_message(f"   {statut}")
    
    def _repartir_par_jours(self, details_points):
        """
        Répartit les points de livraison sur plusieurs jours avec une limite de 10h de service par jour.
        Retourne une liste de listes, chaque sous-liste représentant une journée de travail.
        """
        if not details_points:
            return []
            
        JOURNEE_MAX = 10 * 60  # 10 heures en minutes
        jours = []
        jour_actuel = []
        temps_ecoule = 0
        heure_debut_jour = 7 * 60  # 7h du matin en minutes
        
        for point in details_points:
            # Si c'est le premier point du jour ou si on dépasse la limite de la journée
            if not jour_actuel or (temps_ecoule + point.get('temps_service', 0)) > JOURNEE_MAX:
                if jour_actuel:  # Si ce n'est pas le premier jour, on ajoute le retour au dépôt
                    jours.append(jour_actuel)
                # Nouvelle journée
                jour_actuel = []
                temps_ecoule = 0
                heure_actuelle = heure_debut_jour
            
            # Calculer l'heure d'arrivée pour ce point
            heure_arrivee = heure_actuelle + point.get('temps_trajet', 0)
            
            # Vérifier si on doit attendre avant de commencer le service
            fenetre_debut = point.get('fenetre', (0, 24*60))[0]
            attente = max(0, fenetre_debut - heure_arrivee)
            heure_debut_service = heure_arrivee + attente
            
            # Mettre à jour les informations du point
            point['heure_arrivee'] = heure_arrivee
            point['attente'] = attente
            point['heure_debut_service'] = heure_debut_service
            point['heure_fin_service'] = heure_debut_service + point.get('temps_service', 0)
            
            # Ajouter le point à la journée actuelle
            jour_actuel.append(point)
            
            # Mettre à jour le temps écoulé et l'heure actuelle
            temps_ecoule = point['heure_fin_service'] - heure_debut_jour
            heure_actuelle = point['heure_fin_service']
        
        # Ajouter le dernier jour
        if jour_actuel:
            jours.append(jour_actuel)
            
        return jours

    def _formater_heure(self, minutes):
        """Convertit des minutes depuis minuit en format HHhMM."""
        h = int(minutes // 60)
        m = int(minutes % 60)
        return f"{h:02d}h{m:02d}"
    
    def _generer_carte_tournee(self, resultat: Dict):
        """Génère la carte de la tournée avec répartition sur plusieurs jours si nécessaire."""
        try:
            if not resultat or "details_par_point" not in resultat:
                self.afficher_message("\nAucune donnée de tournée disponible pour générer la carte.")
                return
            
            # Créer un dossier pour les cartes s'il n'existe pas
            dossier_cartes = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cartes_tournees")
            os.makedirs(dossier_cartes, exist_ok=True)
            
            # Générer un nom de fichier unique avec horodatage
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            nom_fichier = f"carte_tournee_{timestamp}.html"
            self.chemin_carte = os.path.join(dossier_cartes, nom_fichier)
            
            # Limiter le nombre de points pour la carte (jusqu'à 500 points)
            max_points = 500
            if len(resultat["details_par_point"]) > max_points:
                self.afficher_message(f"\n\nATTENTION: La carte sera limitée à {max_points} points pour des raisons de performance.")
                step = len(resultat["details_par_point"]) / max_points
                indices = [int(i * step) for i in range(max_points)]
                details_carte = [resultat["details_par_point"][i] for i in indices]
            else:
                details_carte = resultat["details_par_point"]
            
            # Répartir les points sur plusieurs jours si nécessaire
            jours_travail = self._repartir_par_jours(details_carte)
            
            # Préparer les données pour la carte (tous les jours)
            route_complete = ["Dépôt"]
            details_complets = [{
                "arrivee": "Dépôt",
                "heure_arrivee": 0,
                "fenetre": (0, 24*60),
                "attente": 0,
                "retard": 0,
                "statut": "Départ"
            }]
            
            # Afficher la répartition par jour et préparer les données pour la carte
            self.afficher_message("\n" + "="*80)
            self.afficher_message("RÉPARTITION DES LIVRAISONS PAR JOUR")
            self.afficher_message("="*80)
            
            for i, jour in enumerate(jours_travail, 1):
                self.afficher_message(f"\nJOUR {i} :")
                for point in jour:
                    heure_livraison = self._formater_heure(point.get('heure_debut_service', 0))
                    self.afficher_message(f"  - {point['arrivee']} : {heure_livraison}")
                    
                    # Ajouter les points à la route complète
                    route_complete.append(point["arrivee"])
                    details_complets.append({
                        "arrivee": point["arrivee"],
                        "heure_arrivee": point["heure_arrivee"],
                        "heure_livraison": heure_livraison,
                        "fenetre": point.get("fenetre", (0, 24*60)),
                        "attente": point.get("attente", 0),
                        "retard": point.get("retard", 0),
                        "statut": f"Livraison à {heure_livraison}",
                        "jour": f"Jour {i}"
                    })
            
            # Générer la carte avec tous les jours
            generer_carte(route_complete, details_complets, self.chemin_carte, jours_travail)
            
            # Activer le bouton d'affichage de la carte
            self.btn_afficher_carte.config(state=tk.NORMAL)
            
            # Afficher les informations sur la carte générée
            self.afficher_message("\n" + "-" * 80)
            self.afficher_message("CARTE DE LA TOURNÉE")
            self.afficher_message("-" * 80)
            self.afficher_message(f"\nCarte générée avec succès : {self.chemin_carte}")
            self.afficher_message("   Cliquez sur 'Afficher la carte' pour l'ouvrir dans votre navigateur.")
            
        except Exception as e:
            self.afficher_message(f"\nERREUR lors de la génération de la carte: {str(e)}")
            self.chemin_carte = None
            self.btn_afficher_carte.config(state=tk.DISABLED)

# Point d'entrée principal
if __name__ == "__main__":
    import tkinter as tk
    from tkinter import ttk, messagebox
    
    # Créer et lancer l'application
    app = ApplicationTournees()
    app.mainloop()