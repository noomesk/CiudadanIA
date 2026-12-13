"""Ubica en el mapa el directorio oficial de la Registraduría (fuentes/registraduria_sedes.csv) -> fuentes/nacional_registraduria.csv.
Usa scripts/directorio_geocodificar.py. Uso: python3 -I scripts/registraduria_geocodificar.py"""
import os, sys
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, AQUI)
import directorio_geocodificar as dg
dg.principal(os.path.join(dg.F, "registraduria_sedes.csv"), os.path.join(dg.F, "nacional_registraduria.csv"))
