"""Internal OULAD baseline using cohort features."""
from .score import trained


def recommend(catalog,state,k=3):
    return trained("cohort").recommend(catalog,state,k)
