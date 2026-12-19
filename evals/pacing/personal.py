"""Internal OULAD baseline using personal features."""
from .score import trained


def recommend(catalog,state,k=3):
    return trained("personal").recommend(catalog,state,k)
