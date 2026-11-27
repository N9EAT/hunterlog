'''
County Hunter add-on for Hunterlog.

Everything for the county hunting features lives in this package so that it
stays separate from upstream Hunterlog code. The only upstream touch point on
the Python side is one line in api.py that creates CountyHunterApi.
'''

from county_hunter.api import CountyHunterApi

__all__ = ['CountyHunterApi']
