# -*- coding: utf-8 -*-
"""
QuESt Planning - explan constraints to be considered in the model
Authors: C. Newlun and W. Olis
"""

import pyomo.environ as pm
import numpy as np
import pandas as pd
from pyomo.environ import inequality


class ExplanConstraints:

    def __init__(self, data_handler):
        '''
        Initialize ExplanConstraints class
        '''
        
        self._scenario = data_handler.scenario
        #Define data_handler
        self.data_handler = data_handler
        self.index = self.data_handler.data_ls.index
        
        if data_handler.block_selection.lower() == 'Full_year'.lower() or data_handler.block_selection.lower() == 'Full_year_MY'.lower():
            self.start_hr = data_handler.start_hr
            self.end_hr = data_handler.end_hr
            self.last_hr = data_handler.last_hr
            self.first_hr = data_handler.first_hr
            print('start_hr:', self.start_hr, 'end_hr:', self.end_hr)
            print('last_hr:', self.last_hr, 'first_hr:', self.first_hr)
        else:
            self.start_hr = 0  
            self.end_hr = 167#can we just make this data_handler.end_hr
            
        # ES min SOC (%)
        self.ini_level = data_handler.ini_level
        # End-of-period SOC lower bound.  Defaults to ini_level when not set
        # (preserves behaviour for configs that do not specify terminal_level).
        self.terminal_level = getattr(data_handler, 'terminal_level', self.ini_level)
        # First planning year — used to apply ini_level only at s=1,i=0 of the
        # first year; all other day-start resets use terminal_level.
        self._first_year = data_handler.years[0]
        
        #Define year gap for weighting
        self.year_gap = data_handler.year_gap
        self.year_gap_array = data_handler.year_gap_array
        # Tax crediit final year & initialize ITC and PTC
        self.tax_credit_end_year = data_handler.tax_credit_end_year
        self.total_itc = 0
        self.total_ptc = 0
        #System name
        self.system = data_handler.system
        
        
        
        # Frozensets for O(1) membership tests in constraint rules.
        # All 13 structures are only ever used with "in" — never iterated —
        # so frozenset is a safe, faster drop-in for tuple(zip(...)).
        self.storage_tuple = frozenset(zip(
            data_handler.bus_sto_num, data_handler.tech_nums['storage']))
        self.thermal_nuclear_tuple = frozenset(zip(
            data_handler.bus_therm_num, data_handler.tech_nums['nuclear']))
        self.thermal_tuple = frozenset(zip(
            data_handler.bus_therm_num, data_handler.tech_nums['thermal']))
        self.candidate_tuple = frozenset(zip(
            data_handler.bus_cand_num, data_handler.tech_nums['candidates']))
        self.upv_tuple = frozenset(zip(
            data_handler.bus_upv_ex_num, data_handler.tech_nums['upv_ex']))
        self.solar_can_tuple = frozenset(zip(
            data_handler.bus_solar_can_num, data_handler.tech_nums['upv_can']))
        self.wind_ex_tuple = frozenset(zip(
            data_handler.bus_wind_ex_num, data_handler.tech_nums['wind_ex']))
        self.wind_can_tuple = frozenset(zip(
            data_handler.bus_wind_can_num, data_handler.tech_nums['wind_can']))
        self.es_can_tuple = frozenset(zip(
            data_handler.bus_es_can_num, data_handler.tech_nums['storage_cand']))
        self.ren_tuple = frozenset(zip(
            data_handler.bus_ren_num, data_handler.tech_nums['renewables']))
        self.exist_tuple = frozenset(zip(
            data_handler.bus_exist_num, data_handler.tech_nums['exist']))
        self.cand_tuple = frozenset(zip(
            data_handler.bus_cand_num, data_handler.tech_nums['candidates']))
        self.dr_tuple = frozenset(zip(
            data_handler.bus_cand_num, data_handler.tech_nums['dr']))
        
        # Gen_nm to Bus_num to Bus_name to Tech
        self.gen_map_info = data_handler.load_data[self.index('gen')][['Gen_num',
                                                           'Bus_num', 'Bus', 'Tech', 'Tech_Num']]
        self.tech_map_info = data_handler.load_data[self.index('tech')][[
            'Tech', 'Tech_Name', 'Tech_Num']]

        # Pre-computed Gen_num → Tech name dict for storage candidates.
        # Used by cStoreMinSysInv to avoid per-invocation DataFrame lookups.
        _gen_df = data_handler.load_data[self.index('gen')]
        self._gen_num_to_tech = dict(zip(
            _gen_df['Gen_num'].astype(int), _gen_df['Tech']))
        
        # MVA Base
        self.mva_base = data_handler.mva_base
        # hour weight
        self.hour_duration = data_handler.hour_duration
        # Transmission expansion sum
        self.trans_sum = 0

        # ------------------------------------------------------------------
        # Pre-computed per-bus lookup dicts for cPwrBal (and related rules).
        # Built once here so constraint rules avoid O(L) scans, DataFrame
        # .loc filters, and np.intersect1d calls on every invocation.
        # ------------------------------------------------------------------
        _ren_set = frozenset(data_handler.tech_nums['renewables'])
        _sto_set = frozenset(data_handler.tech_nums['storage'])

        # Branch incidence: bus → lists of incident line numbers
        self.bus_out_lines = {}   # from_bus → [line numbers leaving that bus]
        self.bus_in_lines  = {}   # to_bus   → [line numbers entering that bus]
        for (l, fb, tb) in data_handler.line_bus_num:
            self.bus_out_lines.setdefault(int(fb), []).append(l)
            self.bus_in_lines.setdefault(int(tb), []).append(l)

        # Generator sets per bus
        self.bus_gen_dict = {}    # bus → ndarray of all gen_nums at that bus
        self.bus_ren_dict = {}    # bus → list of renewable gen_nums at that bus
        self.bus_sto_dict = {}    # bus → list of storage gen_nums at that bus
        for bus, grp in data_handler.bus_gen_num.groupby('Bus_num'):
            gnums = grp['Gen_num'].values.astype(int)
            self.bus_gen_dict[int(bus)] = gnums
            self.bus_ren_dict[int(bus)] = [g for g in gnums if g in _ren_set]
            self.bus_sto_dict[int(bus)] = [g for g in gnums if g in _sto_set]

        # ------------------------------------------------------------------
        # Block-selection integer constant — resolved ONCE here so that
        # constraint rules (cSOC_old, cThermRup, cThermRdwn, …) never call
        # str.lower() + string comparison on every invocation.
        # Eliminates millions of redundant string comparisons during build.
        # ------------------------------------------------------------------
        _bs = data_handler.block_selection.lower()
        if _bs in ('full_year', 'full_year_my'):
            self._block = 'full_year'
        elif _bs == 'peak_week_season':
            self._block = 'peak_week_season'
        elif _bs == 'repr_weeks':
            self._block = 'repr_weeks'
        elif _bs in ('repr_weeks_linked', 'repr_weeks_chrono_linked'):
            # Repr_Weeks_Chrono_Linked differs from Repr_Weeks_Linked only in
            # its input data (real weeks); the SOC formulation is identical.
            self._block = 'repr_weeks_linked'
        elif _bs == 'repr_3days_season':
            self._block = 'repr_3days_season'
        elif _bs == 'repr_3days_season_linked':
            self._block = 'repr_3days_season_linked'
        elif _bs == 'seasonal_blocks':
            self._block = 'seasonal_blocks'
        elif _bs == 'peak_day':
            self._block = 'peak_day'
        else:
            self._block = _bs  # fallback

        # Representative-period blocks that use the uniform SOC convention
        # (SOC[s,i] = SOC at the start of hour i; cSOCreset / cSOCeodmax /
        # cSOCterm).  Seasons 1-4 have M_s = data_handler.M hours (72 or 168);
        # the peak block s = 5 has M_s = self._M_peak hours (24 or 168).
        self._rep_blocks = ('repr_3days_season', 'repr_3days_season_linked',
                            'repr_weeks', 'repr_weeks_linked')
        # Full_Year: one chronological block t = 0..M-1 (M = 8760).  The season
        # label s of hour t is not monotonic (December is s = 1 again), so all
        # hour-to-hour coupling uses the position t and looks the label up in
        # self._fy_s (t -> s, including t = M -> season of the last hour, the
        # same key that explan_optimizer appends to soc_s_i).
        self._fy_s = None
        if self._block == 'full_year':
            _sm = data_handler.season_map
            _sm = _sm[_sm.columns[0]] if isinstance(_sm, pd.DataFrame) else _sm
            _vals = [int(v) for v in np.asarray(_sm).ravel()]
            self._fy_s = dict(enumerate(_vals))
            self._fy_s[len(_vals)] = _vals[-1]
        # Blocks that use the uniform SOC convention (cSOCreset / cSOCeodmax /
        # cSOCterm, SOC bounds over soc_s_i).
        self._uniform_blocks = self._rep_blocks + ('full_year',)
        self._linked = self._block in ('repr_3days_season_linked', 'repr_weeks_linked')
        self._M_peak = 168 if self._block in ('repr_weeks', 'repr_weeks_linked') else 24

        # Pre-compute first_hr as a frozenset for O(1) membership tests
        # (previously np.array(self.first_hr) was rebuilt on every cSOC_old call)
        if hasattr(data_handler, 'first_hr') and data_handler.first_hr is not None:
            self._first_hr_set = frozenset(data_handler.first_hr)
        else:
            self._first_hr_set = frozenset()
        
        
    @property
    def scenario(self):
        '''
        Define scenario - check if we need
        '''
        return self._scenario

    @scenario.setter
    def scenario(self, value):
        '''
        Set scenario to user-defined value - check if we need
        '''
        self._scenario = value

    def set_expressions(self, model):
        '''
        Set expressions for optimization model.
        Per-group timing is printed so slow constraint families are visible.
        '''
        import time as _time

        def _timed(name, fn):
            t0 = _time.perf_counter()
            fn(model)
            print(f'  {name}: {_time.perf_counter()-t0:.1f}s')

        print('Building constraints...')
        _timed('energy_storage',          self.energy_storage_constraints)
        _timed('thermal_generator',       self.thermal_generator_constraints)
        _timed('renewable_generator',     self.renewable_generator_constraints)
        _timed('policy',                  self.policy_constraints)
        _timed('transmission',            self.transmission_constraints)
        _timed('power_balance',           self.power_balance_constraints)
        _timed('investment',              self.investment_constraints)
        _timed('reliability_resilience',  self.reliability_and_resilience_constraints)
        _timed('dr_and_ee',               self.dr_and_ee_constraints)
        _timed('obj_and_cost_breakdown',  self.obj_and_cost_breakdown)

        
    def energy_storage_constraints(self, model):
        '''
        Define the energy storage constraints of the optimization model
        '''
        model.cSOC_old = pm.Constraint(model.B_G_sto, model.Y, model.S_I, rule=self.cSOC_old)
        # Boundary resets and non-LDES end-of-day upper bound.  Active only for
        # the representative blocks in self._rep_blocks (Repr_3Days_Season(_Linked),
        # Repr_Weeks(_Linked)); all other blocks return Skip and keep their
        # resets inside cSOC_old.
        model.cSOCreset = pm.Constraint(
            model.B_G_sto, model.Y, model.S_I, rule=self.cSOCreset)
        model.cSOCeodmax = pm.Constraint(
            model.B_G_sto, model.Y, model.S_I, rule=self.cSOCeodmax)
        model.cSOCterm = pm.Constraint(model.B_G_sto, model.Y, model.S,   rule=self.cSOCterm)

        # Cross-season SOC linking for Repr_3Days_Season_Linked and
        # Repr_Weeks_Linked (LDES only).  The SOC_inter variable and S_inter
        # set are only declared in those cases (see explan_optimizer.py).
        if self._linked:
            model.cSOCinter = pm.Constraint(
                model.B_G_ldes, model.Y, model.S_inter, rule=self.cSOCinter)
            model.cSOCannual = pm.Constraint(
                model.B_G_ldes, model.Y, rule=self.cSOCannual)
            model.cSOCmaxLast = pm.Constraint(
                model.B_G_ldes, model.Y, model.soc_s_i, rule=self.cSOCmaxLast)
            model.cSOCminLast = pm.Constraint(
                model.B_G_ldes, model.Y, model.soc_s_i, rule=self.cSOCminLast)

        # SOC bounds.  Representative blocks bound every SOC index including the
        # terminal index i = M_s (Issue 2); other blocks keep S_I unchanged.
        _soc_idx = model.soc_s_i if self._block in self._uniform_blocks else model.S_I
        model.cChDsch = pm.Constraint(
            model.B_G_sto, model.Y, model.S_I, rule=self.cChDsch)
        model.cSOCmax = pm.Constraint(
            model.B_G_sto, model.Y, _soc_idx, rule=self.cSOCmax)
        model.cSOCmin = pm.Constraint(
            model.B_G_sto, model.Y, _soc_idx, rule=self.cSOCmin)
        model.cStoremax = pm.Constraint(
            model.B_G_sto, model.Y, rule=self.cStoremax)
        model.cStoremin = pm.Constraint(
            model.B_G_sto, model.Y, rule=self.cStoremin)

        # cNonESsto: storage generators must have P_gen == 0 (dispatch via Pdis only).
        # Indexed over B_G_sto — no branch check, no Constraint.Skip.
        # Note: the original cNonES also had a non-storage branch (Pdis+Pcha==0),
        # but Pdis and Pcha are only declared over B_G_sto so that branch was
        # unreachable dead code.  It is not replicated here.
        model.cNonESsto = pm.Constraint(
            model.B_G_sto, model.Y, model.S_I, rule=self.cNonESsto)

        

        
    def thermal_generator_constraints(self, model):
        '''
        Define the thermal generation constraints of the optimization model
        '''
        # Use B_G_thermal (sparse: ~64 pairs in RTS) instead of full B_G (448).
        # cThermMax/Min/Rup/Rdwn previously iterated all B_G and returned
        # Constraint.Skip for ~86% of pairs.  Safety guards are retained.
        model.cThermMax = pm.Constraint(
            model.B_G_thermal, model.Y, model.S_I, rule=self.cThermMax)
        model.cThermMin = pm.Constraint(
            model.B_G_thermal, model.Y, model.S_I, rule=self.cThermMin)
        #add reserves option flag
        if self.data_handler.reserves_option:
            # cPRegMax/Spin/Flex split into storage and non-storage rules,
            # each indexed over its own sparse set — no per-call branch check.
            model.cPRegMaxSto = pm.Constraint(
                model.B_G_sto, model.Y, model.S_I, rule=self.cPRegMaxSto)
            model.cPRegMaxGen = pm.Constraint(
                model.B_G_non_sto, model.Y, model.S_I, rule=self.cPRegMaxGen)
            model.cPSpinMaxSto = pm.Constraint(
                model.B_G_sto, model.Y, model.S_I, rule=self.cPSpinMaxSto)
            model.cPSpinMaxGen = pm.Constraint(
                model.B_G_non_sto, model.Y, model.S_I, rule=self.cPSpinMaxGen)
            model.cPFlexMaxSto = pm.Constraint(
                model.B_G_sto, model.Y, model.S_I, rule=self.cPFlexMaxSto)
            model.cPFlexMaxGen = pm.Constraint(
                model.B_G_non_sto, model.Y, model.S_I, rule=self.cPFlexMaxGen)
            model.cPRegMin = pm.Constraint(
                model.Y, model.S_I, rule=self.cPRegMin)
            model.cPSpinMin = pm.Constraint(
                model.Y, model.S_I, rule=self.cPSpinMin)
            model.cPFlexMin = pm.Constraint(
                model.Y, model.S_I, rule=self.cPFlexMin)
            # Belt-and-suspenders: force all BTM co-located resource reserve
            # variables to zero (covers Gas_LL_Cand, Li_Ion_Cand_LL_Cand,
            # Solar_LL_Cand, Wind_LL_Cand via B_G_LL).
            model.cLLNoReserve = pm.Constraint(
                model.B_G_LL, model.Y, model.S_I, rule=self.cLLNoReserve)

        if self.data_handler.block_selection.lower() != 'seasonal_blocks':
            model.cThermRup = pm.Constraint(
                model.B_G_thermal, model.Y, model.S_I, rule=self.cThermRup)
            model.cThermRdwn = pm.Constraint(
                model.B_G_thermal, model.Y, model.S_I, rule=self.cThermRdwn)

    def renewable_generator_constraints(self, model):
        '''
        Define the renewable generation constraints of the optimization model
        '''
        # Each constraint is indexed over its own sparse (b,g) set instead of
        # all of B_G.  This eliminates the 84–99% Constraint.Skip overhead that
        # occurred when iterating all 448 B_G pairs per (y,s,i).  Safety guards
        # inside the rule bodies are retained unchanged.
        model.cPVExist = pm.Constraint(
            model.B_G_pv_ex, model.Y, model.S_I, rule=self.cPVExist)
        model.cPVCand = pm.Constraint(
            model.B_G_solar_can, model.Y, model.S_I, rule=self.cPVCand)
        model.cWindExist = pm.Constraint(
            model.B_G_wind_ex, model.Y, model.S_I, rule=self.cWindExist)
        # Existing hydro, profile-driven (empty set when the dataset has no hydro.csv).
        model.cHydroExist = pm.Constraint(
            model.B_G_hydro_ex, model.Y, model.S_I, rule=self.cHydroExist)
        # Use sparse B_G_wind_can set instead of full B × G Cartesian product.
        # For 200 buses × 500 generators the full product yields 100 000 index
        # tuples per (y,s,i); B_G_wind_can contains only the ~20–50 actual
        # wind-candidate bus-gen pairs.  The safety guard inside the rule is
        # retained unchanged.
        model.cWindCan = pm.Constraint(
            model.B_G_wind_can, model.Y, model.S_I, rule=self.cWindCan)

    def policy_constraints(self, model):
        '''
        Define the policy constraints of the optimization model
        '''
        model.cRenAnnual = pm.Constraint(model.B_G_ren,
                                              model.Y, rule=self.cRenAnnual)

        if self.data_handler.rps_policy:
            model.cRPS = pm.Constraint(model.Y, rule=self.cRPS)

        if self.data_handler.co2_policy:
            model.cCO2emm = pm.Constraint(
                model.B_G_carbon, model.Y,  rule=self.cCO2emm)
            model.cCO2emmLimit = pm.Constraint(
                model.Y, rule=self.cCO2emmLimit)
            
        if self.data_handler.co2_intensity_policy:
            model.cCO2int = pm.Constraint(
                model.Y,  rule=self.cCO2int)
            model.cCO2intLimit = pm.Constraint(
                model.Y,  rule=self.cCO2intLimit)
            

    def transmission_constraints(self, model):
        '''
        Define the transmission constraints of the optimization model
        '''
        if self.data_handler.tx_model != 'copper_sheet':
            #model.cTxFlwBounds = pm.Constraint(
                #model.L, model.Y, model.S_I, rule=self.cTxFlwBounds)
            model.cTxFlwUpper = pm.Constraint(
                model.L, model.Y, model.S_I, rule=self.cTxFlwUpper)
            model.cTxFlwLower = pm.Constraint(
                model.L, model.Y, model.S_I, rule=self.cTxFlwLower)
            #model.cTxFlwFw = pm.Constraint(model.L, model.Y, model.S_I, rule=self.cTxFlwFw)
            #model.cTxFlwBw = pm.Constraint(model.L, model.Y, model.S_I, rule=self.cTxFlwBw)
            
            if self.data_handler.tx_model == 'dc':#Only use if DC power flow is modeled
                model.cDCPF = pm.Constraint(model.L,model.Y, model.S_I, rule=self.cDCPF)
                model.cThetaDiffMax = pm.Constraint(model.L,model.Y, model.S_I, rule=self.cThetaDiffMax)
                model.cThetaDiffMin = pm.Constraint(model.L,model.Y, model.S_I, rule=self.cThetaDiffMin)
                model.cSlackBus = pm.Constraint(model.B, model.Y, model.S_I, rule=self.cSlackBus)
        
        #if self.data_handler.tx_model == 'copper_sheet':
            #fix PF to 0
            #model.PF[model.L, model.Y, model.S_I].fix(0)

    def power_balance_constraints(self, model):
        '''
        Define the power balance constraints of the optimization model
        '''
        if self.data_handler.tx_model != 'copper_sheet':
            model.cPwrBal = pm.Constraint(model.B, model.Y, model.S_I, rule=self.cPwrBal)
        model.cLNSMax = pm.Constraint(model.B, model.Y, model.S_I, rule=self.cLNSMax)
        if self.data_handler.large_load_option:
            model.cLLnet = pm.Constraint(model.B_LL, model.Y, model.S_I, rule=self.cLLnet)
            model.cLLCurtLimit = pm.Constraint(model.B_LL, model.Y, model.S_I,rule=self.cLLCurtLimit)
            model.cLLResourceRequirement = pm.Constraint(model.B_LL, model.Y, rule=self.cLLResourceRequirement)
            if self.data_handler.enable_workload_shifting:
                # cWSSourceCap: cannot defer more than the scheduled load in any hour
                model.cWSSourceCap = pm.Constraint(
                    model.B_LL, model.Y, model.S_I, rule=self.cWSSourceCap)
                # cWSBudget: per-site, per-season 10% (ws_gamma) energy budget
                model.cWSBudget = pm.Constraint(
                    model.B_LL, model.Y, model.S, rule=self.cWSBudget)
                # cWSDayBalance: per-day energy neutrality — enforces 24-h horizon
                # by requiring shifted-out == shifted-in within each representative day.
                # Cross-day shifting is not modelled (consistent with BESS SOC reset).
                model.cWSDayBalance = pm.Constraint(
                    model.B_LL, model.Y, model.S_days, rule=self.cWSDayBalance)
        if self.data_handler.tx_model == 'copper_sheet':
            model.cPwrBal_CopperSheet = pm.Constraint(model.Y, model.S_I, rule=self.cPwrBal_CopperSheet)

    def investment_constraints(self, model):
        '''
        Define the investement constraints for generation and transmission of the optimization model
        '''
        model.cPCapTotal = pm.Constraint(model.B_G, model.Y, rule=self.cPCapTotal)
        model.cStoreCapTotal = pm.Constraint(model.B_G, model.Y, rule=self.cStoreCapTotal)

        model.cRetirements = pm.Constraint(
            model.B_G, model.Y, rule=self.cRetirements)
        
        #if self.data_handler.tx_model != 'copper_sheet':
        model.cBusInvMaxAnnual = pm.Constraint(
                model.B_G_can, model.Y, rule=self.cBusInvMaxAnnual)
        model.cBusInvMaxTotal = pm.Constraint(
                model.B_G_can, rule=self.cBusInvMaxTotal)
        if self.data_handler.large_load_option:
            model.cLLNGInvMax = pm.Constraint(
                model.B_G_LL_ng, rule=self.cLLNGInvMax)
            model.cLLBESSPowerInvMax = pm.Constraint(
                model.B_G_LL_sto, rule=self.cLLBESSPowerInvMax)
            model.cLLBESSEnergyInvMax = pm.Constraint(
                model.B_G_LL_sto, rule=self.cLLBESSEnergyInvMax)
            
        model.cSystWindMax = pm.Constraint(
            rule=self.cSystWindMax)
        model.cSystPVMax = pm.Constraint(
            rule=self.cSystPVMax)
        model.cSystGasMax = pm.Constraint(
            rule=self.cSystGasMax)

        # RTE study: optional minimum system-wide storage investment floors.
        if self.data_handler.storage_min_invest:
            model.STORAGE_MIN_TECHS = pm.Set(
                initialize=[item['tech']
                            for item in self.data_handler.storage_min_invest])
            model.storage_min_mw = pm.Param(
                model.STORAGE_MIN_TECHS,
                initialize={item['tech']: item['min_mw']
                            for item in self.data_handler.storage_min_invest})
            model.cStoreMinSysInv = pm.Constraint(
                model.STORAGE_MIN_TECHS, rule=self.cStoreMinSysInv)

        # RTE study: optional maximum system-wide storage investment ceilings.
        if self.data_handler.storage_max_invest:
            model.STORAGE_MAX_TECHS = pm.Set(
                initialize=[item['tech']
                            for item in self.data_handler.storage_max_invest])
            model.storage_max_mw = pm.Param(
                model.STORAGE_MAX_TECHS,
                initialize={item['tech']: item['max_mw']
                            for item in self.data_handler.storage_max_invest})
            model.cStoreMaxSysInv = pm.Constraint(
                model.STORAGE_MAX_TECHS, rule=self.cStoreMaxSysInv)

        if self.data_handler.resource_bus_limit_dict:
            model.cResourceByBus = pm.Constraint(
                model.B_G_can, rule=self.cResourceByBus)
        
        '''
        keep for now...'
        
        model.cTxCapTotalwDelay = pm.Constraint(
            model.L, model.Y, rule=self.cTxCapTotalwDelay)
        '''
        
        model.cTxCapTotalnoDelay = pm.Constraint(
            model.L, model.Y,model.Y1, rule=self.cTxCapTotalnoDelay)
        model.cTxCapInvMax = pm.Constraint(
            model.L, rule=self.cTxCapInvMax)
        model.cTxCapSystMax = pm.Constraint(
            rule=self.cTxCapSystMax)
        model.cTechAvail = pm.Constraint(
            model.B_G_can, model.Y, rule=self.cTechAvail)


    def reliability_and_resilience_constraints(self, model):
        '''
        Define the reliability and resilience constraints of the optimization model
        '''
        # prm_option False -> no planning reserve margin (energy-only adequacy).
        if not getattr(self.data_handler, 'prm_option', True):
            return
        if self.data_handler.regional_load_growth is not None:
            model.cPRM = pm.Constraint(model.R, model.Y, rule=self.cPRM)
        else:
            model.cPRM = pm.Constraint(model.Y, rule=self.cPRM)
        

    def dr_and_ee_constraints(self, model):
        '''
        Define the demand response and energy efficiency constraints of the optimization model
        '''
        model.cDRMax = pm.Constraint(
            model.B_G_dr, model.Y, model.S_I, rule=self.cDRMax)
        model.cDRgenMax = pm.Constraint(
            model.B_G_dr, model.Y, model.S_I, rule=self.cDRgenMax)
        model.cDRnoAnc = pm.Constraint(
            model.B_G_dr, model.Y, model.S_I, rule=self.cDRnoAnc)
        model.cDRopMax = pm.Constraint(
            model.B_G_dr, model.Y, rule=self.cDRopMax)
        model.cDRSystMax = pm.Constraint(
            model.B_G_dr, rule=self.cDRSystMax)
        model.cDRnoInv = pm.Constraint(
            model.B_G_dr, model.Y, rule=self.cDRnoInv)

    def obj_and_cost_breakdown(self, model):
        '''
        Define the objective and cost breakdown constraints of the optimization model
        '''
        model.cGenInvCostAnnual = pm.Constraint(
            model.Y, rule=self.cGenInvCostAnnual)
        #model.cNGH2Costconv = pm.Constraint(
            #model.Y, rule=self.cNGH2Costconv)
        model.cTxInvCostAnnual = pm.Constraint(
            model.Y, rule=self.cTxInvCostAnnual)
        
        model.cFOMCostAnnual = pm.Constraint(
            model.Y, rule=self.cFOMCostAnnual)
        model.cVOMCostAnnual = pm.Constraint(
            model.Y, rule=self.cVOMCostAnnual)
        model.cFuelCostAnnual = pm.Constraint(
            model.Y, rule=self.cFuelCostAnnual)
        model.cLNSCostAnnual = pm.Constraint(
            model.Y, rule=self.cLNSCostAnnual)
        
        model.cTotalCostAnnual = pm.Constraint(
            model.Y, rule=self.cTotalCostAnnual)

        model.cLLCurtCost = pm.Constraint(
            model.Y, rule=self.cLLCurtCost)
        if self.data_handler.large_load_option:
            model.cLLGenInvCostAnnual = pm.Constraint(
                model.Y, rule=self.cLLGenInvCostAnnual)
            model.cLLOpsCostAnnual = pm.Constraint(
                model.Y, rule=self.cLLOpsCostAnnual)
        
        model.OBJ = pm.Objective(rule=self.cOBJ)
                
        model.cESReplaceCostSum = pm.Constraint(
                rule=self.cESReplaceCostSum)
        model.cESReplaceCost = pm.Constraint(model.B_G_sto_cand,
                                                           rule=self.cESReplaceCost)
                    
        model.cITCAnnual = pm.Constraint(
                model.Y, rule=self.cITCAnnual)
        model.cPTCAnnual = pm.Constraint(
                model.Y, rule=self.cPTCAnnual)
        
                 

    def cSOC_old(self, model, b, g, y, s, i):
        '''
        Energy Storage SOC calculation.
        Dispatches on self._block (pre-computed integer constant) instead of
        repeated str.lower() comparisons on every invocation.
        self._first_hr_set (frozenset) replaces np.array(self.first_hr) per call.
        TODO: add regulating reserves into this calculation
        '''
        if (b, g) not in self.storage_tuple:
            return pm.Constraint.Skip

        block = self._block

        if block == 'full_year':
            # One chronological block, t = i = 0..M-1 (M = 8760), uniform
            # convention: SOC[s(t),t] is the SOC at the START of hour t.
            #     SOC[s(t+1),t+1] = SOC[s(t),t] + rte*Pcha[t] - Pdis[t]
            # The season label of hour t+1 comes from self._fy_s, so the
            # December wrap (s = 4 -> 1) is handled.  Resets, day-end bounds
            # and the terminal bound are in cSOCreset / cSOCeodmax / cSOCterm.
            M = self.data_handler.M
            flow = model.rte_eff[g] * model.Pcha[b, g, y, s, i] - model.Pdis[b, g, y, s, i]
            if ((b, g) not in model.B_G_ldes
                    and (i + 1) % 24 == 0 and (i + 1) < M):
                # Non-LDES day-end (daily resets, decision D3-2): SOC[t+1] is
                # the next day's reset, so the end-of-day energy is an expression.
                return model.SOC[b, g, y, s, i] + flow >= self.terminal_level * model.Store[b, g, y]
            return model.SOC[b, g, y, self._fy_s[i + 1], i + 1] == model.SOC[b, g, y, s, i] + flow

        elif block == 'peak_week_season':
            delta = 1
            if (b, g) in model.B_G_ldes:
                if i == self.start_hr:
                    reset = self.ini_level if y == self._first_year else self.terminal_level
                    return model.SOC[b, g, y, s, i] == reset * model.Store[b, g, y]
                elif i == self.end_hr:
                    return model.SOC[b, g, y, s, i] >= self.terminal_level * model.Store[b, g, y]
                else:
                    SOCpre = model.SOC[b, g, y, s, i - 1]
                    return model.SOC[b, g, y, s, i] == SOCpre + (model.rte_eff[g] * model.Pcha[b, g, y, s, i] - model.Pdis[b, g, y, s, i]) * delta
            else:
                if i in [0, 24, 48, 72, 96, 120, 144]:
                    # First day of each year (i=0, s=1) → ini_level; all others → terminal_level.
                    if i == 0 and s == 1:
                        reset = self.ini_level
                    else:
                        reset = self.terminal_level
                    return model.SOC[b, g, y, s, i] == reset * model.Store[b, g, y]
                elif i in [23, 47, 71, 95, 119, 143, 167]:
                    return model.SOC[b, g, y, s, i] >= self.terminal_level * model.Store[b, g, y]
                else:
                    SOCpre = model.SOC[b, g, y, s, i - 1]
                    return model.SOC[b, g, y, s, i] == SOCpre + (model.rte_eff[g] * model.Pcha[b, g, y, s, i] - model.Pdis[b, g, y, s, i]) * delta

        elif block in self._rep_blocks:
            # Uniform convention: SOC[s,i] is the SOC at the START of hour i.
            #     SOC[s,i+1] = SOC[s,i] + rte * Pcha[s,i] - Pdis[s,i]     (dt = 1 h)
            # Every (s,i) in S_I writes exactly one dynamics relation, so every
            # hour's flow is counted exactly once.  Boundary resets are in
            # cSOCreset, terminal bounds in cSOCterm, cross-season linking in
            # cSOCinter / cSOCannual.
            # Repr_3Days: M_s = 72 (s=1-4), 24 (s=5).  Repr_Weeks: M_s = 168 (all s).
            M_s = self._M_s(s)
            flow = model.rte_eff[g] * model.Pcha[b, g, y, s, i] - model.Pdis[b, g, y, s, i]
            if ((b, g) not in model.B_G_ldes
                    and (i + 1) % 24 == 0 and (i + 1) < M_s):
                # Non-LDES intermediate day-end (i = 23, 47 for 3-day blocks;
                # i = 23, 47, ..., 143 for weeks).
                # SOC[i+1] is the next day's reset, so the end-of-day energy is
                # an expression:  SOC[i] + flow >= terminal_level * Store.
                # Any surplus above the next day's reset level is lost.
                return model.SOC[b, g, y, s, i] + flow >= self.terminal_level * model.Store[b, g, y]
            return model.SOC[b, g, y, s, i + 1] == model.SOC[b, g, y, s, i] + flow

        elif block == 'seasonal_blocks':
            if (b, g) in model.B_G_ldes:
                if i == 0 and s == 1:
                    # Every year's first season starts at ini_level.
                    return model.SOC[b, g, y, s, i] == self.ini_level * model.Store[b, g, y]
                elif i == 4 and s == 4:
                    return model.SOC[b, g, y, s, i] >= self.terminal_level * model.Store[b, g, y]
                elif i == 0 and s != 1:
                    SOCpre = model.SOC[b, g, y, s - 1, 4]
                    return model.SOC[b, g, y, s, i] == SOCpre + (model.rte_eff[g] * model.Pcha[b, g, y, s, i] - model.Pdis[b, g, y, s, i]) * model.season_time_weight[s, i]
                else:
                    SOCpre = model.SOC[b, g, y, s, i - 1]
                    return model.SOC[b, g, y, s, i] == SOCpre + (model.rte_eff[g] * model.Pcha[b, g, y, s, i] - model.Pdis[b, g, y, s, i]) * model.season_time_weight[s, i]
            else:
                if i == 0:
                    # First day of each year (s=1) → ini_level; all other seasons → terminal_level.
                    reset = self.ini_level if s == 1 else self.terminal_level
                    return model.SOC[b, g, y, s, i] == reset * model.Store[b, g, y]
                elif i == 5:
                    return model.SOC[b, g, y, s, i] >= self.terminal_level * model.Store[b, g, y]
                else:
                    SOCpre = model.SOC[b, g, y, s, i - 1]
                    return model.SOC[b, g, y, s, i] == SOCpre + (model.rte_eff[g] * model.Pcha[b, g, y, s, i] - model.Pdis[b, g, y, s, i]) * model.season_time_weight[s, i]

        elif block == 'peak_day':
            delta = 1
            if (b, g) in model.B_G_ldes:
                if i == self.start_hr:
                    # peak_day has a single block per year — always use ini_level.
                    return model.SOC[b, g, y, s, i] == self.ini_level * model.Store[b, g, y]
                elif i == self.end_hr:
                    return model.SOC[b, g, y, s, i] >= self.terminal_level * model.Store[b, g, y]
                else:
                    SOCpre = model.SOC[b, g, y, s, i - 1]
                    return model.SOC[b, g, y, s, i] == SOCpre + (model.rte_eff[g] * model.Pcha[b, g, y, s, i] - model.Pdis[b, g, y, s, i]) * delta
            else:
                if i == 0:
                    # peak_day has a single day per year — always use ini_level.
                    return model.SOC[b, g, y, s, i] == self.ini_level * model.Store[b, g, y]
                elif i == 23:
                    return model.SOC[b, g, y, s, i] >= self.terminal_level * model.Store[b, g, y]
                else:
                    SOCpre = model.SOC[b, g, y, s, i - 1]
                    return model.SOC[b, g, y, s, i] == SOCpre + (model.rte_eff[g] * model.Pcha[b, g, y, s, i] - model.Pdis[b, g, y, s, i]) * delta

        return pm.Constraint.Skip

    def _M_s(self, s):
        '''
        Number of hours in representative block s.

        Repr_3Days_Season(_Linked): 72 for s = 1-4, 24 for the peak day s = 5.
        Repr_Weeks(_Linked): 168 for all s = 1-5 (the peak block is a week).
        '''
        return self._M_peak if s == 5 else self.data_handler.M

    def cSOCreset(self, model, b, g, y, s, i):
        '''
        SOC boundary resets for the representative blocks
        (Repr_3Days_Season(_Linked), Repr_Weeks(_Linked)).

        Non-LDES (daily balance), at every day start i = 24d:
            SOC[s,24d] = L * Store,  L = ini_level if (s=1, d=0) else terminal_level
        LDES, at i = 0:
            Unlinked blocks:  SOC[s,0] = (ini_level if s=1 else terminal_level) * Store
            Linked blocks:    SOC[1,0] = ini_level * Store
                              SOC[s,0] = SOC_inter[s-1]           s = 2,3,4
                              SOC[5,0] = terminal_level * Store   (peak block)
        Full_Year (one chronological block, t = i):
            LDES:     SOC[t=0] = ini_level * Store (no other reset)
            Non-LDES: SOC[t=24d] = L * Store, L = ini_level if d = 0 else terminal_level

        Indexed over B_G_sto x Y x S_I.  Other blocks return Skip (their
        resets remain inside cSOC_old).
        '''
        if (b, g) not in self.storage_tuple:
            return pm.Constraint.Skip
        block = self._block
        if block not in self._uniform_blocks:
            return pm.Constraint.Skip

        if block == 'full_year':
            if (b, g) in model.B_G_ldes:
                if i != 0:
                    return pm.Constraint.Skip
                return model.SOC[b, g, y, s, 0] == self.ini_level * model.Store[b, g, y]
            if i % 24 != 0:
                return pm.Constraint.Skip
            level = self.ini_level if i == 0 else self.terminal_level
            return model.SOC[b, g, y, s, i] == level * model.Store[b, g, y]

        if (b, g) in model.B_G_ldes:
            if i != 0:
                return pm.Constraint.Skip
            if self._linked and s in (2, 3, 4):
                return model.SOC[b, g, y, s, 0] == model.SOC_inter[b, g, y, s - 1]
            level = self.ini_level if s == 1 else self.terminal_level
            return model.SOC[b, g, y, s, 0] == level * model.Store[b, g, y]

        if i % 24 != 0:
            return pm.Constraint.Skip
        level = self.ini_level if (s == 1 and i == 0) else self.terminal_level
        return model.SOC[b, g, y, s, i] == level * model.Store[b, g, y]

    def cSOCeodmax(self, model, b, g, y, s, i):
        '''
        Upper bound on non-LDES end-of-day energy at intermediate day-ends
        (i = 24d + 23 < M_s - 1: i = 23, 47 for 3-day blocks; i = 23, ..., 143
        for weeks), where no SOC variable holds the end-of-day state:

            SOC[s,i] + rte*Pcha[s,i] - Pdis[s,i] <= soc_max * Store

        The last day of each block is bounded through SOC[s,M_s] by cSOCmax.
        Full_Year: day-ends i = 23, 47, ..., 8735 (M_s = 8760).
        Indexed over B_G_sto x Y x S_I; representative blocks and Full_Year.
        '''
        if (b, g) not in self.storage_tuple or (b, g) in model.B_G_ldes:
            return pm.Constraint.Skip
        if self._block not in self._uniform_blocks:
            return pm.Constraint.Skip
        M_s = self.data_handler.M if self._block == 'full_year' else self._M_s(s)
        if not ((i + 1) % 24 == 0 and (i + 1) < M_s):
            return pm.Constraint.Skip
        flow = model.rte_eff[g] * model.Pcha[b, g, y, s, i] - model.Pdis[b, g, y, s, i]
        return model.SOC[b, g, y, s, i] + flow <= float(self.data_handler.soc_max) * model.Store[b, g, y]

    def cSOCterm(self, model, b, g, y, s):
        '''
        Terminal SOC lower bound for the last hour of each block:

            SOC[s,M_s] >= terminal_level * Store
            M_s = 72 (s=1-4), 24 (s=5) for Repr_3Days; 168 (all s) for Repr_Weeks

        Applies to non-LDES in all representative blocks, LDES in the unlinked
        blocks, and the LDES peak block in the linked blocks.  Linked LDES
        seasons 1-4 are skipped: their end state enters SOC_inter (cSOCinter)
        and the year-end bound is cSOCannual.  No dynamics are written here
        (SOC[M_s] is defined by cSOC_old).
        Full_Year: one terminal point for all storage,
            SOC[s(M), M] >= terminal_level * Store   (M = 8760; LDES annual balance),
        written once, for s = s(M); other s return Skip.

        Indexed over B_G_sto x Y x S.
        '''
        if (b, g) not in self.storage_tuple:
            return pm.Constraint.Skip
        block = self._block
        if block == 'full_year':
            M = self.data_handler.M
            if s != self._fy_s[M]:
                return pm.Constraint.Skip
            return model.SOC[b, g, y, s, M] >= self.terminal_level * model.Store[b, g, y]
        if block not in self._rep_blocks:
            return pm.Constraint.Skip
        if self._linked and (b, g) in model.B_G_ldes and s in (1, 2, 3, 4):
            return pm.Constraint.Skip
        M_s = self._M_s(s)
        return model.SOC[b, g, y, s, M_s] >= self.terminal_level * model.Store[b, g, y]

    def cSOCinter(self, model, b, g, y, s):
        """End-of-season SOC for the linked blocks (LDES, s = 1..4).

        Repr_3Days_Season_Linked (M = 72) and Repr_Weeks_Linked (M = 168).
        The representative M-h block of season s is repeated n_s times
        (n_s = season_time_weight[s, .], the same weight applied to dispatch
        costs).  SOC after the last repetition is

            SOC_inter[b, g, y, s] == SOC[s,0] + n_s * (SOC[s,M] - SOC[s,0])

        SOC_inter[s] initialises season s+1 (cSOCreset) for s = 1..3 and is
        the end-of-year SOC for s = 4 (cSOCannual).

        Indexed over: B_G_ldes x Y x S_inter, S_inter = {1, 2, 3, 4}.
        Only registered for Repr_3Days_Season_Linked / Repr_Weeks_Linked.
        """
        n_s = pm.value(model.season_time_weight[s, 0])
        M = self.data_handler.M
        return model.SOC_inter[b, g, y, s] == model.SOC[b, g, y, s, 0] + n_s * (
            model.SOC[b, g, y, s, M] - model.SOC[b, g, y, s, 0])

    def cSOCannual(self, model, b, g, y):
        """Annual LDES balance for the linked blocks (Repr_3Days_Season_Linked,
        Repr_Weeks_Linked).

        SOC[1,0] = ini_level * Store is fixed by cSOCreset.  The end-of-year
        SOC must satisfy

            SOC_inter[b, g, y, 4] >= terminal_level * Store[b, g, y]

        With ini_level == terminal_level this is "end >= start".
        Indexed over B_G_ldes x Y.
        """
        return model.SOC_inter[b, g, y, 4] >= self.terminal_level * model.Store[b, g, y]

    def _soc_last_rep(self, model, b, g, y, s, i):
        """SOC at hour i of the LAST repetition of block s:
        SOC[s,i] + (n_s - 1) * (SOC[s,M] - SOC[s,0])."""
        n_s = pm.value(model.season_time_weight[s, 0])
        M = self.data_handler.M
        return model.SOC[b, g, y, s, i] + (n_s - 1) * (
            model.SOC[b, g, y, s, M] - model.SOC[b, g, y, s, 0])

    def cSOCmaxLast(self, model, b, g, y, s, i):
        """Upper SOC bound on the last repetition of block s (linked LDES, s = 1..4).

        SOC is linear in the repetition index, so bounding the first
        repetition (cSOCmax) and the last (this rule) bounds all of them.
        Indexed over B_G_ldes x Y x soc_s_i; season 5 is skipped.
        """
        if s == 5:
            return pm.Constraint.Skip
        return self._soc_last_rep(model, b, g, y, s, i) <= float(self.data_handler.soc_max) * model.Store[b, g, y]

    def cSOCminLast(self, model, b, g, y, s, i):
        """Lower SOC bound on the last repetition of block s (linked LDES, s = 1..4).

        Indexed over B_G_ldes x Y x soc_s_i; season 5 is skipped.
        """
        if s == 5:
            return pm.Constraint.Skip
        return self._soc_last_rep(model, b, g, y, s, i) >= float(self.data_handler.soc_min) * model.Store[b, g, y]


    def cChDsch(self, model, b, g, y, s, i):
        '''
        This enforces that the sum of the charge/discharge power and reserves does not exceed the cumulative invested power size of the ES
        '''

        if (b, g) in self.storage_tuple:
            return model.Pcha[b, g, y, s, i] + model.Pdis[b, g, y, s, i] + model.P_Reg[b, g, y, s, i] + model.P_Spin[b, g, y, s, i] + model.P_Flex[b, g, y, s, i] <= model.P_cap_total[b, g, y]
        else:
            return pm.Constraint.Skip


    def cSOCmax(self, model, b, g, y, s, i):
        '''
        SOC has to be less than or equal to the battery's upper limit- KEEP CJN
        '''
        if (b, g) in self.storage_tuple:
           
            return model.SOC[b, g, y, s, i] <= float(self.data_handler.soc_max) * model.Store[b, g, y]
            # self.data_handler.scalars.loc['SOC_up_limit']['Value'])/100
        else:
            return pm.Constraint.Skip

    def cSOCmin(self, model, b, g, y, s, i):
        '''
        SOC has to be greater than or equal to the battery's lower limit.

        Exception: the constraint is skipped at the initial reset timestep
        (s=1, i=0, all years) because cSOC_old forces SOC == ini_level * Store
        at that step, which may be below soc_min by design (e.g. ini_level=0).
        Applying cSOCmin there would create an infeasibility whenever ini_level
        < soc_min and Store > 0.
        '''
        if (b, g) in self.storage_tuple:
            # Skip the initial reset step for every planning year — SOC is set
            # by cSOC_old (ini_level) at s=1, i=0, which may legitimately be
            # below soc_min.
            if s == 1 and i == 0:
                return pm.Constraint.Skip
            return model.SOC[b, g, y, s, i] >= float(self.data_handler.soc_min) * model.Store[b, g, y]
        else:
            return pm.Constraint.Skip


    def constraint1_i(self, model, b, g, y):
        '''
        Define model.Store -- the energy capacity
        **Optional constraint**
        '''
        if (b, g) in self.storage_tuple:
            return model.Store[b, g, y] == model.es_duration[g] * model.P_cap_total[b, g, y]
        else:
            return pm.Constraint.Skip

    
    def cStoremax(self, model, b, g, y):
        '''
        Define Max energy storage capacity
        '''
        if (b, g) in self.storage_tuple:

            return model.Store[b, g, y] <= model.es_max_duration[g] * model.P_cap_total[b, g, y]
        else:
            return pm.Constraint.Skip

    def cStoremin(self, model, b, g, y):
        '''
        Define minimum energy storage capacity
        '''
        if (b, g) in self.storage_tuple:
            # print((str(b), str(g)))
            return model.Store[b, g, y] >= model.es_min_duration[g] * model.P_cap_total[b, g, y]
        else:
            return pm.Constraint.Skip
    
    def cNonES(self, model, b, g, y, s, i):
        '''
        Ensures ES has no P_gen and no gen has Pcha and Pdis.
        Original rule retained for reference; replaced by cNonESsto.
        Note: the non-storage branch (Pdis+Pcha==0) was unreachable dead code
        because Pdis/Pcha are only declared over B_G_sto, so (b,g) in this
        rule was always in storage_tuple.
        '''
        if (b, g) in self.storage_tuple:
            return model.P_gen[b, g, y, s, i] == 0
        else:
            return pm.Constraint.Skip

    def cNonESsto(self, model, b, g, y, s, i):
        '''
        Storage generators must have P_gen == 0 (dispatch via Pdis only).
        Indexed over B_G_sto — no branch check needed, no Constraint.Skip.
        Replaces the storage branch of cNonES.
        '''
        return model.P_gen[b, g, y, s, i] == 0
    
    '''
    %%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
    2.) Thermal Generator Constraints
    %%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
    '''

    def cThermMax(self, model, b, g, y, s, i):
        '''
        Thermal generation limit - upper bound
        **thermal_tuple is optional**
        '''
        if (b, g) in self.thermal_tuple:
            return model.P_gen[b, g, y, s, i] + model.P_Reg[b, g, y, s, i] + model.P_Spin[b, g, y, s, i] + model.P_Flex[b, g, y, s, i] <= model.P_cap_total[b, g, y]
        else:
            return pm.Constraint.Skip

    def cThermMin(self, model, b, g, y, s, i):
        '''
        Enforce thermal generation minimum stable level
        '''
       
        if (b, g) in self.thermal_tuple and y < model.gen_ret_yr[g] and ((b, g) not in self.candidate_tuple):
            return model.P_gen[b, g, y, s, i] + model.P_Reg[b, g, y, s, i] + model.P_Spin[b, g, y, s, i]+model.P_Flex[b, g, y, s, i] >= model.P_cap_min[g]
        elif (b, g) in self.thermal_tuple and y >= model.gen_ret_yr[g]:
            if model.gen_ret_cap[g] < model.P_cap_min[g]:
                return model.P_gen[b, g, y, s, i]+ model.P_Reg[b, g, y, s, i] + model.P_Spin[b, g, y, s, i]+model.P_Flex[b, g, y, s, i]  >= (model.P_cap_min[g]-model.gen_ret_cap[g])
            elif model.gen_ret_cap[g] >= model.P_cap_min[g]:
               return model.P_gen[b, g, y, s, i]+ model.P_Reg[b, g, y, s, i] + model.P_Spin[b, g, y, s, i]+model.P_Flex[b, g, y, s, i]  >= 0
        else:
            return pm.Constraint.Skip
    
    def cThermRup(self, model, b, g, y, s, i):
        '''
        Ramping constraint - ramp up. Uses self._block instead of
        repeated str.lower() comparisons. Safety guard retained.
        '''
        if (b, g) not in self.thermal_tuple:
            return pm.Constraint.Skip
        if self._block == 'full_year':
            # Chronological predecessor (t-1) with its own season label; the
            # previous season-boundary branches indexed P_gen at (s, t) pairs
            # that are not in S_I (KeyError) and mishandled the December wrap.
            if i == 0:
                return pm.Constraint.Skip
            P_diff = model.P_gen[b, g, y, s, i] - model.P_gen[b, g, y, self._fy_s[i - 1], i - 1]
            return P_diff <= model.G_ramp[g] * model.P_cap_total[b, g, y]
        else:
            if i == 0:
                return pm.Constraint.Skip
            P_diff = model.P_gen[b, g, y, s, i] - model.P_gen[b, g, y, s, i-1]
            return P_diff <= model.G_ramp[g] * model.P_cap_total[b, g, y]

    def cThermRdwn(self, model, b, g, y, s, i):
        '''
        Ramping constraint - ramp down. Safety guard retained.
        '''
        if (b, g) not in self.thermal_tuple:
            return pm.Constraint.Skip
        if i == 0:
            return pm.Constraint.Skip
        s_prev = self._fy_s[i - 1] if self._block == 'full_year' else s
        P_diff = model.P_gen[b, g, y, s_prev, i-1] - model.P_gen[b, g, y, s, i]
        return P_diff <= model.G_ramp[g] * model.P_cap_total[b, g, y]

    def cPRegMax(self, model, b, g, y, s, i):
        '''
        Ramping constraints - Regulation - 5min -- Upper Bound  
        '''
        if (b, g) in self.storage_tuple:
            return model.P_Reg[b, g, y, s, i] <= model.Pdis[b, g, y, s, i]*5*model.G_ramp[g]
        else:
            return model.P_Reg[b, g, y, s, i] <= model.P_gen[b, g, y, s, i]*5*model.G_ramp[g]

    def cPSpinMax(self, model, b, g, y, s, i):
        '''
        Ramping constraints - Spinning - 10min -- Upper Bound
        '''

        if (b, g) in self.storage_tuple:
            return model.P_Spin[b, g, y, s, i] <= model.Pdis[b, g, y, s, i]*10*model.G_ramp[g]
        else:
            return model.P_Spin[b, g, y, s, i] <= model.P_gen[b, g, y, s, i]*10*model.G_ramp[g]

    def cPFlexMax(self, model, b, g, y, s, i):
        '''
        Ramping constraints - Flexibility -- Upper Bound
        Original branching rule retained for reference; replaced in practice
        by the split pair cPFlexMaxSto / cPFlexMaxGen.
        '''
        if (b, g) in self.storage_tuple:
            return model.P_Flex[b, g, y, s, i] <= model.Pdis[b, g, y, s, i]*60*model.G_ramp[g]
        else:
            return model.P_Flex[b, g, y, s, i] <= model.P_gen[b, g, y, s, i]*60*model.G_ramp[g]

    # ------------------------------------------------------------------
    # Split reserve upper-bound rules (Fix K).
    # cPRegMax / cPSpinMax / cPFlexMax each had a storage_tuple branch
    # check on every call. Splitting into sto + non-sto variants removes
    # the branch entirely — no membership test, no Constraint.Skip.
    # ------------------------------------------------------------------
    def cPRegMaxSto(self, model, b, g, y, s, i):
        '''Reg reserve upper bound — storage generators (Pdis-based).
        Co-located BTM storage (Li_Ion_Cand_LL_Cand) is excluded:
        BTM resources are not available to the grid operator for reserve.
        '''
        if (b, g) in model.B_G_LL_sto:
            return pm.Constraint.Skip
        return model.P_Reg[b, g, y, s, i] <= model.Pdis[b, g, y, s, i] * 5 * model.G_ramp[g]

    def cPRegMaxGen(self, model, b, g, y, s, i):
        '''Reg reserve upper bound — non-storage generators (P_gen-based).
        Co-located BTM NG (Gas_LL_Cand) is excluded:
        BTM resources are not available to the grid operator for reserve.
        '''
        if (b, g) in model.B_G_LL_ng:
            return pm.Constraint.Skip
        return model.P_Reg[b, g, y, s, i] <= model.P_gen[b, g, y, s, i] * 5 * model.G_ramp[g]

    def cPSpinMaxSto(self, model, b, g, y, s, i):
        '''Spinning reserve upper bound — storage generators.
        Co-located BTM storage (Li_Ion_Cand_LL_Cand) is excluded.
        '''
        if (b, g) in model.B_G_LL_sto:
            return pm.Constraint.Skip
        return model.P_Spin[b, g, y, s, i] <= model.Pdis[b, g, y, s, i] * 10 * model.G_ramp[g]

    def cPSpinMaxGen(self, model, b, g, y, s, i):
        '''Spinning reserve upper bound — non-storage generators.
        Co-located BTM NG (Gas_LL_Cand) is excluded.
        '''
        if (b, g) in model.B_G_LL_ng:
            return pm.Constraint.Skip
        return model.P_Spin[b, g, y, s, i] <= model.P_gen[b, g, y, s, i] * 10 * model.G_ramp[g]

    def cPFlexMaxSto(self, model, b, g, y, s, i):
        '''Flexibility reserve upper bound — storage generators.
        Co-located BTM storage (Li_Ion_Cand_LL_Cand) is excluded.
        '''
        if (b, g) in model.B_G_LL_sto:
            return pm.Constraint.Skip
        return model.P_Flex[b, g, y, s, i] <= model.Pdis[b, g, y, s, i] * 60 * model.G_ramp[g]

    def cPFlexMaxGen(self, model, b, g, y, s, i):
        '''Flexibility reserve upper bound — non-storage generators.
        Co-located BTM NG (Gas_LL_Cand) is excluded.
        '''
        if (b, g) in model.B_G_LL_ng:
            return pm.Constraint.Skip
        return model.P_Flex[b, g, y, s, i] <= model.P_gen[b, g, y, s, i] * 60 * model.G_ramp[g]

    def cPRegMin(self, model, y, s, i):
        '''
        Ramping constraints - Regulation - 5min -- Lower Bound
        Co-located BTM resources (B_G_LL) are excluded from the supply-side
        summation: they are not dispatchable by the grid operator for reserve.
        '''
        eligible = [(b, g) for (b, g) in model.B_G if (b, g) not in model.B_G_LL]
        if s == 5:# Peak block
            return sum(model.P_Reg[b, g, y, s, i] for (b, g) in eligible) == 0
        else:
            return sum(model.P_Reg[b, g, y, s, i] for (b, g) in eligible) >= sum(model.load_full[b, y, s, i] for b in model.B) * float(self.data_handler.reg_res_req)
            # self.data_handler.scalars.loc['Reg_Res_Req']['Value'])/100
    def cPSpinMin(self, model, y, s, i):
        '''
        Ramping constraints - Spinning - 10min -- Lower Bound
        Co-located BTM resources (B_G_LL) are excluded from the supply-side
        summation: they are not dispatchable by the grid operator for reserve.
        '''
        eligible = [(b, g) for (b, g) in model.B_G if (b, g) not in model.B_G_LL]
        if s == 5:#Peak block
            return sum(model.P_Spin[b, g, y, s, i] for (b, g) in eligible) == 0
        else:
            return sum(model.P_Spin[b, g, y, s, i] for (b, g) in eligible) >= sum(model.load_full[b, y, s, i] for b in model.B) * float(self.data_handler.spin_res_req)
            #float(self.data_handler.scalars.loc['Spin_Res_Req']['Value'])/100

    def cPFlexMin(self, model, y, s, i):
        '''
        Ramping constraints - Flexibility -- Lower Bound
        Co-located BTM resources (B_G_LL) are excluded from the supply-side
        summation: they are not dispatchable by the grid operator for reserve.
        '''
        eligible = [(b, g) for (b, g) in model.B_G if (b, g) not in model.B_G_LL]
        if s == 5:#Peak block
            return sum(model.P_Flex[b, g, y, s, i] for (b, g) in eligible) == 0
        else:
            return sum(model.P_Flex[b, g, y, s, i] for (b, g) in eligible) >= sum(model.load_full[b, y, s, i] for b in model.B) * float(self.data_handler.flex_res_req)
            #return sum(model.P_Flex[b, g, y, s, i] for (b, g) in model.B_G) >= sum(model.P_gen[b, g, y, s, i] for (b, g) in model.B_G_wind) * float(self.data_handler.flex_res_w_req) + sum(model.P_gen[b, g, y, s, i] for (b, g) in model.B_G_pv) * float(self.data_handler.flex_res_s_req)
            # self.data_handler.scalars.loc['Flex_Res_W_Req']['Value'])/100
            # self.data_handler.scalars.loc['Flex_Res_S_Req']['Value'])/100

    def cLLNoReserve(self, model, b, g, y, s, i):
        '''
        Belt-and-suspenders zero-forcing constraint for all co-located BTM
        candidate resources (Gas_LL_Cand, Li_Ion_Cand_LL_Cand,
        Solar_LL_Cand, Wind_LL_Cand).

        BTM resources serve the large load's private energy needs and are
        not dispatchable by the grid operator for reserve services.
        Forces P_Reg = P_Spin = P_Flex = 0 for all (b,g) in B_G_LL.

        Works in concert with:
          - Change 1: skip guards in cPReg/Spin/FlexMaxSto/Gen
          - Change 2: B_G_LL filtered from cPReg/Spin/FlexMin summations
        '''
        return (model.P_Reg[b, g, y, s, i] +
                model.P_Spin[b, g, y, s, i] +
                model.P_Flex[b, g, y, s, i]) == 0
    '''
    %%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
    3.) Renewable Generator Constraints
    %%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
    '''

    def cPVExist(self, model, b, g, y, s, i):
        '''
        Existing PV generator dispatch
        '''
        if (b, g) in self.upv_tuple:
            return model.P_gen[b, g, y, s, i] == model.solar_ex[b, g, y, s, i] - model.Curt[b, g, y, s, i]


        else:
            return pm.Constraint.Skip



    def cPVCand(self, model, b, g, y, s, i):
        '''
        Candidate PV generator dispatch
        '''
        if (b, g) in self.solar_can_tuple:

            return model.P_gen[b, g, y, s, i] == model.solar_can_cf[b, g, y, s, i]*model.P_cap_total[b, g, y] - model.Curt[b, g, y, s, i]

        else:
            return pm.Constraint.Skip

    def cWindExist(self, model, b, g, y, s, i):
        '''
        Existing Wind generator dispatch
        '''
        if (b, g) in self.wind_ex_tuple:
            return model.P_gen[b, g, y, s, i] == model.wind_ex[b, g, y, s, i] - model.Curt[b, g, y, s, i]

        else:
            return pm.Constraint.Skip

    def cHydroExist(self, model, b, g, y, s, i):
        '''
        Existing hydro dispatch (run-of-river).

        hydro_ex[b,g,y,s,i] is the hourly hydro availability (MW at nameplate
        P_cap[g]) from hydro.csv, mapped to the same representative periods as
        the existing solar/wind profiles.  It is scaled by P_cap_total/P_cap so
        that retirements (RetYr/RetCap in gen.csv) remove the generation:

            P_gen = hydro_ex * P_cap_total / P_cap - Curt

        Curt follows the same convention as cWindExist / cPVExist.
        Indexed over B_G_hydro_ex x Y x S_I (empty when there is no hydro.csv).
        '''
        cap = float(pm.value(model.P_cap[g]))
        if cap <= 0:
            return model.P_gen[b, g, y, s, i] == 0
        return model.P_gen[b, g, y, s, i] == (
            model.hydro_ex[b, g, y, s, i] * model.P_cap_total[b, g, y] / cap
            - model.Curt[b, g, y, s, i])

    def cWindCan(self, model, b, g, y, s, i):
        '''
        Candidate Wind generator dispatch
        '''
        if (b, g) in self.wind_can_tuple:

            return model.P_gen[b, g, y, s, i] == model.wind_can_cf[b, g, y, s, i]*model.P_cap_total[b, g, y] - model.Curt[b, g, y, s, i]

        else:
            return pm.Constraint.Skip

    def cCurtMax(self, model, b, g, y, s, i):
        '''
        Limit curtailment to only renewable generators 
        '''
        if (b, g) in self.ren_tuple:
            return model.Curt[b, g, y, s, i] <= model.P_gen[b, g, y, s, i]
        elif (b, g) not in self.ren_tuple:
            return model.Curt[b, g, y, s, i] == 0
        else:
            return pm.Constraint.Skip


    '''
    %%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
    4.) Policy constraints
    %%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
    '''

    def cRenAnnual(self, model, b, g, y):
        '''
        Annual renewable generation calculation
        '''
        #-model.Curt[b, g, y, s, i])
        return model.ren_gen[b, g, y] == sum(model.season_time_weight[s,i]*(model.P_gen[b, g, y, s, i])
                                             for (s, i) in model.S_I)


    def cRPS(self, model, y):
        '''
        Renewable portfolio standard constraint
        '''

        return sum(model.ren_gen[b, g, y] for (b, g) in model.B_G_ren) >= model.RPS[y]*(sum(model.season_time_weight[s,i]*model.load_full[b, y, s, i] for (s, i) in model.S_I for b in model.B))


    def cCO2emm(self, model, b, g, y):
        '''
        CO2 emission constraint - carbon intensity calculations
        '''
        if (b, g) in model.B_G_ng and (b, g) in model.B_G_can and y >= 2040:
            return model.CO2_emission[b, g, y] == 0
        else:
            #*(1-model.G_for[g])
            return model.CO2_emission[b, g, y] == sum(model.season_time_weight[s,i]*(model.gen_CO2[g]*(model.P_gen[b, g, y, s, i] + model.P_Reg[b, g, y, s, i] + model.P_Spin[b, g, y, s, i]+model.P_Flex[b, g, y, s, i]))
                                                      for (s, i) in model.S_I)

    def cCO2int(self, model, y):
        '''
        CO2 emission constraint - carbon intensity calculations
        '''
        return model.CO2_intensity[y] == sum(model.CO2_emission[b, g, y] for (b, g) in model.B_G_carbon)/sum(model.season_time_weight[s,i]*(model.load_full[b, y, s, i]) for b in model.B for (s, i) in model.S_I)

    # Define constraint in model

    def cCO2intLimit(self, model, y):
        '''
        CO2 emission constraint - carbon intensity calculations
        '''

        return model.CO2_intensity[y] <= model.CO2_int[y]
        '''
        if y > all_years[0]:
            return sum(model.CO2_emission[b, g, y] for (b, g) in model.B_G) <= (1-model.CO2[y])*sum(model.CO2_emission[b, g, all_years[0]] for (b, g) in model.B_G)
        elif y == all_years[0]:
            return sum(model.CO2_emission[b, g, y] for (b, g) in model.B_G) <= 1.2*6197206
        '''
    

    def cCO2emmLimit(self, model, y):
        '''
        CO2 emission-free generation (% of generation)
        '''
        
        return sum(model.carbon_gen[b, g, y]for (b, g) in model.B_G_carbon) <= (1-model.CO2[y])*sum(model.season_time_weight[s,i]*(model.P_gen[b, g, y, s, i] + model.P_Reg[b, g, y, s, i] + model.P_Spin[b, g, y, s, i]+model.P_Flex[b, g, y, s, i]) for (s, i) in model.S_I for (b, g) in model.B_G)


    '''
    %%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
    5.) Transmission constraints
    %%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
    '''
    def cTxFlwBounds(self, model, l, y, s, i):
        fw_cap = model.line_ex_fw_cap[l] + model.L_cap_total[l, y]
        bw_cap = model.line_ex_bw_cap[l] + model.L_cap_total[l, y]

        if self.data_handler.tx_model == 'Transportation':
            if self.system == 'PNM':
                if l == 5 and y > 2033:
                    bw_cap += 1000
            # forward/backward unified
            return inequality(-bw_cap, model.PF[l, y, s, i], fw_cap)

        elif self.data_handler.tx_model == 'dc':
            return inequality(-bw_cap, model.PF[l, y, s, i], fw_cap)
    def cTxFlwUpper(self, model, l, y, s, i):
        fw_cap = model.line_ex_fw_cap[l]
        inv = model.L_cap_total[l, y]
        return model.PF[l, y, s, i] <= fw_cap + inv

    def cTxFlwLower(self, model, l, y, s, i):
        bw_cap = model.line_ex_bw_cap[l]
        inv = model.L_cap_total[l, y]
        return model.PF[l, y, s, i] >= - (bw_cap + inv)
    
    def cDCPF(self,model, l, y, s, i):
        fb = model.from_bus[l]
        tb = model.to_bus[l]
        theta_diff = model.theta[fb, y, s, i] - model.theta[tb, y, s, i]
        # Normalize by mva_base for numerical stability
        return model.PF[l, y, s, i] - (self.mva_base/model.line_X[l]) * theta_diff == 0
    
    def cThetaDiffMax(self,model, l, y, s, i):
        '''Line angle-difference limit (YAML dc_angle_diff_limit_deg; default 30 deg = pi/6).'''
        theta_diff = model.theta[model.from_bus[l], y, s, i] - model.theta[model.to_bus[l], y, s, i]
        return theta_diff <= np.deg2rad(self.data_handler.dc_angle_diff_limit_deg)

    def cThetaDiffMin(self,model, l, y, s, i):
        '''Line angle-difference limit (YAML dc_angle_diff_limit_deg; default 30 deg = pi/6).'''
        theta_diff = model.theta[model.from_bus[l], y, s, i] - model.theta[model.to_bus[l], y, s, i]
        return theta_diff >= -np.deg2rad(self.data_handler.dc_angle_diff_limit_deg)

    def cSlackBus(self, model,b,y,s,i):
        '''
        Define slack bus (YAML slack_bus; default 113).

        The slack-bus angle is fixed to 0 in ExplanOptimizer (theta[slack].fix(0)), so this
        constraint is redundant and skipped whenever that variable is already fixed.
        '''
        if b == self.data_handler.slack_bus and not model.theta[b, y, s, i].fixed:
            return model.theta[b,y,s,i] == 0
        else:
            return pm.Constraint.Skip
    
                                            
    '''
    %%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
    6.) Power balance
    %%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
    '''
    def cPwrBal(self, model, b, y, s, i):
        '''
        Power Balance constraint.
        Per-bus incidence lists and generator sets are pre-computed in __init__
        (bus_out_lines, bus_in_lines, bus_gen_dict, bus_ren_dict, bus_sto_dict)
        to avoid O(L) scans, DataFrame .loc filters, and np.intersect1d calls
        on every invocation.
        '''
        out_branches = self.bus_out_lines.get(b, [])
        in_branches  = self.bus_in_lines.get(b, [])
        gen_nums     = self.bus_gen_dict.get(b, [])
        gen_ren_nums = self.bus_ren_dict.get(b, [])
        gen_sto_nums = self.bus_sto_dict.get(b, [])

        if self.data_handler.large_load_option:
            # G_LL_NG / G_LL_BESS are Pyomo sets (available at constraint-build
            # time via the model argument) — pre-computation deferred to a future
            # refactor; np.intersect1d retained only for the LL path.
            ll_ng  = np.intersect1d(gen_nums, list(model.G_LL_NG))
            ll_bess = np.intersect1d(gen_sto_nums, list(model.G_LL_BESS))
            grid_gen_nums = np.setdiff1d(gen_nums, ll_ng)
            grid_ren_nums = gen_ren_nums
            grid_sto_nums = np.setdiff1d(gen_sto_nums, ll_bess)
            ll_term = (model.large_load_net[b, y, s, i]
                       if b in model.B_LL else 0)
            return (
                sum(model.P_gen[b, g, y, s, i] for g in grid_gen_nums)
                + sum(model.Pdis[b, g, y, s, i] - model.Pcha[b, g, y, s, i]
                      for g in grid_sto_nums)
                #- sum(model.Curt[b, g, y, s, i] for g in grid_ren_nums)
                + sum(model.PF[l, y, s, i] for l in in_branches)
                - sum(model.PF[l, y, s, i] for l in out_branches)
                == model.load_full[b, y, s, i] + ll_term - model.LNS[b, y, s, i]
            )
        else:
            return (
                sum(model.P_gen[b, g, y, s, i] for g in gen_nums)
                + sum(model.Pdis[b, g, y, s, i] - model.Pcha[b, g, y, s, i]
                      for g in gen_sto_nums)
                #- sum(model.Curt[b, g, y, s, i] for g in gen_ren_nums)
                + sum(model.PF[l, y, s, i] for l in in_branches)
                - sum(model.PF[l, y, s, i] for l in out_branches)
                == model.load_full[b, y, s, i] - model.LNS[b, y, s, i]
            )

    def cPwrBal_CopperSheet(self, model, y, s, i):
        '''
        Power Balance constraint - copper sheet
        '''
        gen_nums = self.data_handler.bus_gen_num['Gen_num'].values.astype(int)
        
        gen_ren_nums = np.intersect1d(
            gen_nums, self.data_handler.tech_nums['renewables'])

        gen_sto_nums = np.intersect1d(
            gen_nums, self.data_handler.tech_nums['storage'])

        return sum(model.P_gen[b, g, y, s, i] for (b,g) in model.B_G) + sum(model.Pdis[b, g, y, s, i]-model.Pcha[b, g, y, s, i] for (b,g) in model.B_G_sto) == sum(model.load_full[b, y, s, i] - model.LNS[b, y, s, i] for b in model.B)
        #- sum(model.Curt[b, g, y, s, i] for (b,g) in model.B_G_ren)
        
    def cLNSMax(self, model, b, y, s, i):
        '''
        Ensure load shed does not exceed the demand for that time step.
        Audit fix: large_load[b,y,s,i] added so LNS can absorb unserved data-center
        demand as well as background system load.  large_load is indexed over all
        buses with default=0, so this has no effect at non-LL buses.
        Without this fix, the DC OPF formulation produces infeasible problems at
        constrained LL buses (e.g., bus 307) where line thermal limits prevent
        full large-load service and there is no LNS slack to absorb the deficit.

        Guard: model.large_load is only declared when large_load_option=True.
        When large_load_option=False, bound LNS by load_full only.
        '''
        if self.data_handler.large_load_option:
            return model.LNS[b, y, s, i] <= (
                model.load_full[b, y, s, i] + model.large_load[b, y, s, i]
            )
        else:
            return model.LNS[b, y, s, i] <= model.load_full[b, y, s, i]

    def cLLnet(self, model, b, y,s,i):
        '''
        Large load net calculation: defines the net demand the data centre
        presents to the grid after all behind-the-meter resources have acted.

        Positive terms on the RHS increase grid demand; negative terms reduce it.

        Components (all variables ≥ 0):
          large_load[b,y,s,i]        - gross scheduled DC demand (Param, unshifted)
          - LL_Curt                  - demand avoidance (alpha curtailment)
          - P_gen[ll_ng]             - BTM NG generation
          - Pdis[ll_bess]            - BTM BESS discharge
          + Pcha[ll_bess]            - BTM BESS charging (draws from grid)
          - WS_P_down (if WS on)     - workload deferred to another hour (reduces load)
          + WS_P_up   (if WS on)     - workload received from another hour (raises load)

        WS_P_down and WS_P_up are distinct from LL_Curt:
          - Curtailment permanently removes work; total annual DC energy falls.
          - Shifting re-schedules work; per-day energy neutrality (cWSDayBalance)
            ensures total energy is preserved within each representative day.
        '''
        if not self.data_handler.large_load_option:
            return pm.Constraint.Skip

        gen_nums = self.data_handler.bus_gen_num.loc[
            self.data_handler.bus_gen_num['Bus_num'] == b
        ]['Gen_num'].values.astype(int)

        ll_ng = np.intersect1d(
            gen_nums,
            list(model.G_LL_NG)
        )

        ll_bess = np.intersect1d(
            gen_nums,
            list(model.G_LL_BESS)
        )

        ws_down = (
            model.WS_P_down[b, y, s, i]
            if self.data_handler.enable_workload_shifting else 0
        )
        ws_up = (
            model.WS_P_up[b, y, s, i]
            if self.data_handler.enable_workload_shifting else 0
        )

        return (
            model.large_load_net[b,y,s,i]
            ==
            model.large_load[b,y,s,i]
            - model.LL_Curt[b,y,s,i]
            - sum(
                model.P_gen[b,g,y,s,i]
                for g in ll_ng
            )
            - sum(
                model.Pdis[b,g,y,s,i]
                for g in ll_bess
            )
            + sum(
                model.Pcha[b,g,y,s,i]
                for g in ll_bess
            )
            - ws_down
            + ws_up
        )
    def cLLCurtLimit(self, model, b, y, s, i):

        if self.data_handler.large_load_flex:
           
            return (
                model.LL_Curt[b,y,s,i]
                <=
                model.LL_Curt_MaxFrac
                * model.large_load[b,y,s,i]
            )    
        else:
            
            return model.LL_Curt[b,y,s,i] ==0
    
    def cLLResourceRequirement(self, model, b, y):
        #print("INSIDE NEW ANNUAL LL CONSTRAINT")
        gen_nums = self.data_handler.bus_gen_num.loc[
            self.data_handler.bus_gen_num['Bus_num'] == b
        ]['Gen_num'].values.astype(int)

        ll_ng = np.intersect1d(
            gen_nums,
            list(model.G_LL_NG)
        )

        ll_bess = np.intersect1d(
            gen_nums,
            list(model.G_LL_BESS)
        )
        
        # Interpretation 3 (audit fix):
        #   - LL_Curt removed from BTM energy numerator: curtailment is demand
        #     avoidance, not on-site generation.  A data center that curtails load
        #     is not supplying energy from BTM resources.
        #   - season_time_weight applied to both sides so beta represents a true
        #     fraction of annual energy served by BTM resources, not an unweighted
        #     representative-period power ratio.
        btm_energy = sum(
            model.season_time_weight[s, i] * (
                sum(model.P_gen[b, g, y, s, i] for g in ll_ng)
                + sum(model.Pdis[b, g, y, s, i]  for g in ll_bess)
            )
            for (s, i) in model.S_I
        )

        ll_energy = sum(
            model.season_time_weight[s, i] * model.large_load[b, y, s, i]
            for (s, i) in model.S_I
        )

        return btm_energy >= model.ll_self_sufficiency * ll_energy

    # ------------------------------------------------------------------
    # Workload-shifting constraints  (EC / ED scenarios)
    # Active only when data_handler.enable_workload_shifting is True.
    # These constraints are registered in power_balance_constraints()
    # and use model.WS_P_down / model.WS_P_up declared in _set_model_var().
    # ------------------------------------------------------------------

    def cWSSourceCap(self, model, b, y, s, i):
        '''
        Cannot defer more workload than is actually scheduled in any hour.

        WS_P_down[b,y,s,i] <= large_load[b,y,s,i]

        This prevents the model from "shifting" phantom demand that does not
        exist (e.g. scheduling recovery of a curtailed hour that had zero load).
        Note: large_load is the fixed baseline (Param), not large_load_net.
        '''
        return model.WS_P_down[b, y, s, i] <= model.large_load[b, y, s, i]

    def cWSBudget(self, model, b, y, s):
        '''
        Per-site, per-season workload-shifting energy budget.

        The total energy deferred within a season (weighted by season_time_weight
        to convert from representative-hour MW to real annual MWh) may not exceed
        ws_gamma (default 10%) of the site's total seasonal DC energy demand.

        sum_i [ w(s,i) * WS_P_down[b,y,s,i] ]
            <= ws_gamma * sum_i [ w(s,i) * large_load[b,y,s,i] ]

        Implementation notes:
          - season_time_weight is 30.431 h for seasons 1-4 and 1 h for season 5,
            so the constraint is correctly weighted across all representative hours.
          - large_load in the denominator is the unshifted baseline (Param), so
            the budget does not shrink as work is rescheduled.
          - WS_P_up is intentionally excluded from the budget: only the energy
            that leaves its original slot (WS_P_down) is counted against the
            allowance, avoiding double-counting.
        '''
        s_i_in_season = [(ss, ii) for (ss, ii) in model.S_I if ss == s]
        if not s_i_in_season:
            return pm.Constraint.Skip

        lhs = sum(
            model.season_time_weight[s, i] * model.WS_P_down[b, y, s, i]
            for (_, i) in s_i_in_season
        )
        rhs = model.ws_gamma * sum(
            model.season_time_weight[s, i] * model.large_load[b, y, s, i]
            for (_, i) in s_i_in_season
        )
        return lhs <= rhs

    def cWSDayBalance(self, model, b, y, s, d):
        '''
        Per-representative-day workload energy neutrality.

        Within each 24-hour representative-day block all deferred workload must
        be recovered in the same block:

            sum_{h=0..23} WS_P_down[b,y,s, d*24+h]
            == sum_{h=0..23} WS_P_up[b,y,s, d*24+h]

        This enforces the 24-hour shifting horizon in the representative-day
        framework.  Because the repr_3days_season block treats each day as an
        independent cycle (BESS SOC resets at the start of every day), it is
        self-consistent to restrict workload shifting to the same cycle.

        Assumption (documented explicitly):
          The cyclic 24-hour window means that a workload near hour 23 of a
          representative day can in principle "wrap" to hour 0 of the same day
          in the optimisation.  This is a standard approximation for repeating
          representative-day patterns and is consistent with how the BESS SOC
          is treated.  Cross-day shifting is not modelled.

        d is the 0-based day index within the season:
          d=0: i in {0..23}
          d=1: i in {24..47}  (seasons 1-4 only)
          d=2: i in {48..71}  (seasons 1-4 only)
        '''
        hours_in_day = [(s, d * 24 + h) for h in range(24)
                        if (s, d * 24 + h) in model.S_I]
        if not hours_in_day:
            return pm.Constraint.Skip

        lhs = sum(model.WS_P_down[b, y, s, i] for (_, i) in hours_in_day)
        rhs = sum(model.WS_P_up[b, y, s, i]   for (_, i) in hours_in_day)
        return lhs == rhs

    '''
    %%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
    7.) Investment Constraints
    %%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
    '''

    def cPCapTotal(self, model, b, g, y):
        '''
        Cumulative generation capacity.

        Candidate capacity equals existing/base capacity plus all investments
        whose lead time has elapsed by year y.
        '''
        if (b, g) in self.candidate_tuple:

            if (
                self.data_handler.block_selection.lower() == 'full_year'
                or self.data_handler.block_selection.lower() == 'full_year_my'
            ):
                return model.P_cap_total[b, g, y] == model.P_cap[g] + model.G_inv[b, g, y]

            else:
                if np.size(self.data_handler.years) >= 20:
                    if y == model.Y.at(1):
                        return model.P_cap_total[b, g, y] == model.P_cap[g]
                    if y > model.Y.at(1) and model.year_gap_array[y] <= 1 and y != model.Y.at(-1):#TODO:check the logic here
                        return model.P_cap_total[b, g, y] == model.P_cap[g] + sum(model.G_inv[b, g, y1] for y1 in range(model.Y.at(1), y-model.G_lt[g]))
                else:
                    # Single-year run: the only year is simultaneously first and last.
                    # Investment must be immediately available for dispatch.
                    if len(self.data_handler.years) == 1:
                        return model.P_cap_total[b, g, y] == model.P_cap[g] + model.G_inv[b, g, y]
                    if y == model.Y.at(1):
                        if self.data_handler.large_load_option and (b,g) in model.B_G_LL:
                            return model.P_cap_total[b, g, y] == model.P_cap[g]+ model.G_inv[b, g, y]
                        else:
                            return model.P_cap_total[b, g, y] == model.P_cap[g]
                    else:
                        index = self.data_handler.years.index(y)
                        if y == self.data_handler.years[-1]:
                            yrs = self.data_handler.years[0:index+1]
                        else:
                            yrs = self.data_handler.years[0:index]
                        return model.P_cap_total[b, g, y] == model.P_cap[g] + sum(model.G_inv[b, g, y1] for y1 in yrs)
        else:
            return pm.Constraint.Skip

    def cStoreCapTotal(self, model, b, g, y):
        '''
        Cumulative ES energy capacity
        TODO: address with lead times for technologies
        '''
        if (b, g) in self.es_can_tuple:

            base_storage = model.P_cap[g] * model.es_min_duration[g]

            if (
                self.data_handler.block_selection.lower() == 'full_year'
                or self.data_handler.block_selection.lower() == 'full_year_my'
            ):
                return model.Store[b, g, y] == base_storage + model.Sto_inv[b, g, y]

            else:
                if (
                    self.data_handler.large_load_option
                    and (b, g) in model.B_G_LL_sto
                ):
                    # Co-located BESS: waive lead time for all planning years.
                    # Mirrors the cPCapTotal B_G_LL branch — co-located BTM
                    # resources are procured alongside the data center, not as
                    # independent grid assets with a separate procurement lead time.
                    online_storage_investment = sum(
                        model.Sto_inv[b, g, y1]
                        for y1 in self.data_handler.years
                        if y1 <= y
                    )
                else:
                    if len(self.data_handler.years) == 1:
                        # Single-year run: waive LeadTime — investment is available
                        # for dispatch in the same year it is made.
                        online_storage_investment = sum(
                            model.Sto_inv[b, g, y1]
                            for y1 in self.data_handler.years
                            if y1 <= y
                        )
                    else:
                        online_storage_investment = sum(
                            model.Sto_inv[b, g, y1]
                            for y1 in self.data_handler.years
                            if y1 + model.G_lt[g] <= y
                        )

                return model.Store[b, g, y] == base_storage + online_storage_investment

        else:
            return pm.Constraint.Skip


    def cRetirements(self, model, b, g, y):
        '''
        P_cap_total calculations & generation retirements
        '''
        if (b, g) in self.exist_tuple:
            if self.data_handler.custom_retirement and (self.data_handler.ng_retirement_year is not None or self.data_handler.nuclear_retirement_year is not None or self.data_handler.coal_retirement_year is not None or self.data_handler.oil_retirement_year is not None):
                if (b, g) in model.B_G_ng and y>=self.data_handler.ng_retirement_year:
                    return model.P_cap_total[b, g, y] == 0
                elif (b, g) in model.B_G_nuc and y>=self.data_handler.nuclear_retirement_year:
                    return model.P_cap_total[b, g, y] == 0
                elif (b, g) in model.B_G_coal and y>=self.data_handler.coal_retirement_year:
                    return model.P_cap_total[b, g, y] == 0
                elif (b, g) in model.B_G_oil and y>=self.data_handler.oil_retirement_year:
                    return model.P_cap_total[b, g, y] == 0
                else:
                    if y >= model.gen_ret_yr[g] and y >= model.gen_planned_yr[g]:
                        return model.P_cap_total[b, g, y] == model.P_cap[g]-model.gen_ret_cap[g]
                    elif y >= model.gen_planned_yr[g] and y < model.gen_ret_yr[g]:
                        return model.P_cap_total[b, g, y] == model.P_cap[g]
                    elif y < model.gen_ret_yr[g]:
                        return model.P_cap_total[b, g, y] == model.P_cap[g]
                    elif y < model.gen_planned_yr[g]:
                        return model.P_cap_total[b, g, y] == 0
            else:
                if y >= model.gen_ret_yr[g] and y >= model.gen_planned_yr[g]:
                    return model.P_cap_total[b, g, y] == model.P_cap[g]-model.gen_ret_cap[g]
                elif y >= model.gen_planned_yr[g] and y < model.gen_ret_yr[g]:
                    return model.P_cap_total[b, g, y] == model.P_cap[g]
                elif y < model.gen_ret_yr[g]:
                    return model.P_cap_total[b, g, y] == model.P_cap[g]
                elif y < model.gen_planned_yr[g]:
                    return model.P_cap_total[b, g, y] == 0
        else:
            return pm.Constraint.Skip

    def cBusInvMaxAnnual(self, model, b, g, y):
        '''
        Planning horizon investment constraints.
        Gas_LL_Cand and Li_Ion_Cand_LL_Cand are excluded here — their
        investment is capped by cLLNGInvMax / cLLBESSPowerInvMax instead.
        '''
        if (b, g) in model.B_G_LL_ng:
            return pm.Constraint.Skip
        if (b, g) in model.B_G_LL_sto:
            return pm.Constraint.Skip
        if (b, g) in self.cand_tuple:
            # Full_Year previously allowed 20*CandCap per bus; it now uses the
            # same caps as every other block (decision D3-4, 2026-12-13).
            if self.data_handler.ldes_switch is False and (b, g) in model.B_G_ldes:
                return model.G_inv[b, g, y] <= 0
            else:
                if len(self.data_handler.years) == 1:
                    # Single-year run: use the normal annual cap (year_gap=1 × CandCap).
                    # The 20× terminal-year relaxation is inappropriate for single-year snapshots.
                    return model.G_inv[b, g, y] <= model.year_gap_array[y]*model.P_cap_cand[g]
                elif y == model.Y.at(-1):
                    return model.G_inv[b, g, y] <= 20*model.P_cap_cand[g] #relax constraint for now...
                else:
                    return model.G_inv[b, g, y] <= model.year_gap_array[y]*model.P_cap_cand[g]
        else:
            return pm.Constraint.Skip

    
    def cBusInvMaxTotal(self, model, b, g):#cjn - removed year index
        '''
        Maximum invested cumulative capacities of candidate technologies by bus.
        Gas_LL_Cand and Li_Ion_Cand_LL_Cand are excluded here — their
        investment is capped by cLLNGInvMax / cLLBESSPowerInvMax instead.
        '''
        if (b, g) in model.B_G_LL_ng:
            return pm.Constraint.Skip
        if (b, g) in model.B_G_LL_sto:
            return pm.Constraint.Skip
        return sum(model.G_inv[b, g, y] for y in model.Y) <= model.P_cap_syst_max[g]

    def cLLNGInvMax(self, model, b, g):
        '''
        Cap total co-located NG investment over the planning horizon using
        LL_NG_Max from the YAML config (onsite_resources.ng.max_capacity_mw).
        Replaces the broken CandCap=0/SystCap=0 path from gen.csv for Gas_LL_Cand.
        Each LL has exactly one bus, so the mapping from (b,g) -> LL id is unique.
        Guard: if no LL is declared at bus b in this config, skip the constraint
        (B_G_LL_ng is already filtered to declared LL buses, but this defensive
        guard prevents a silent StopIteration→RuntimeError hang if that filter
        ever misses a case).
        '''
        ll_id = next((ll for ll in model.LL if model.LL_bus[ll] == b), None)
        if ll_id is None:
            return pm.Constraint.Skip
        return sum(model.G_inv[b, g, y] for y in model.Y) <= model.LL_NG_Max[ll_id]

    def cLLBESSPowerInvMax(self, model, b, g):
        '''
        Cap total co-located BESS power investment over the planning horizon
        using LL_BESS_Power_Max from the YAML config (bess.max_power_mw).
        When bess_candidate: false / max_power_mw: 0, this forces G_inv = 0
        for co-located BESS — correctly implementing Config A (grid-only)
        and preventing the optimizer from silently building BTM storage when
        the config intends none.
        '''
        ll_id = next((ll for ll in model.LL if model.LL_bus[ll] == b), None)
        if ll_id is None:
            return pm.Constraint.Skip
        return sum(model.G_inv[b, g, y] for y in model.Y) <= model.LL_BESS_Power_Max[ll_id]

    def cLLBESSEnergyInvMax(self, model, b, g):
        '''
        Cap total co-located BESS energy investment over the planning horizon
        using LL_BESS_Energy_Max from the YAML config (bess.max_energy_mwh).
        When max_energy_mwh: 0, forces Sto_inv = 0 for co-located BESS.
        Total horizon cap consistent with cLLBESSPowerInvMax and cLLNGInvMax.
        '''
        ll_id = next((ll for ll in model.LL if model.LL_bus[ll] == b), None)
        if ll_id is None:
            return pm.Constraint.Skip
        return sum(model.Sto_inv[b, g, y] for y in model.Y) <= model.LL_BESS_Energy_Max[ll_id]
    
    def cSystWindMax(self, model):
        '''
        Maximum system wind capacity
        '''
        if self.data_handler.system_wide_wind_max is not None:
            scale = 1000.0
            return sum(model.G_inv[b, g, y]/scale for (b, g) in self.wind_can_tuple for y in model.Y) <= self.data_handler.system_wide_wind_max/scale
        else:
            return pm.Constraint.Skip

    def cSystPVMax(self, model):
        '''
        Maximum system solar capacity
        
        '''
        if self.data_handler.system_wide_solar_max is not None:
            scale = 1000.0
            return sum(model.G_inv[b, g, y]/scale for (b, g) in self.solar_can_tuple for y in model.Y) <= self.data_handler.system_wide_solar_max/scale
        else:
            return pm.Constraint.Skip
     
    def cSystGasMax(self, model):
        '''
        Maximum system gas capacity
        
        '''
        if self.data_handler.system_wide_gas_max is not None:
            scale = 1000.0
            return sum(model.G_inv[b, g, y]/scale for (b, g) in model.B_G_ng_can for y in model.Y) <= self.data_handler.system_wide_gas_max/scale
        else:
            return pm.Constraint.Skip

    def cStoreMinSysInv(self, model, tech_name):
        """Minimum system-wide storage investment for RTE study scenarios.

        Requires that the total capacity of technology ``tech_name`` invested
        across all buses and planning years meets or exceeds the floor defined
        in the ``storage_min_invest`` config key.

        Only registered when ``data_handler.storage_min_invest`` is not None
        (see ``investment_constraints``).  Indexed over ``STORAGE_MIN_TECHS``.

        Numerical scaling by 1e3 matches ``cSystWindMax`` / ``cSystPVMax``
        to keep constraint coefficients well-conditioned for the solver.
        """
        pairs = [(b, g) for (b, g) in model.B_G_sto_cand
                 if self._gen_num_to_tech.get(g) == tech_name]
        if not pairs:
            return pm.Constraint.Skip
        scale = 1000.0
        return (
            sum(model.G_inv[b, g, y] / scale
                for (b, g) in pairs
                for y in model.Y)
            >= model.storage_min_mw[tech_name] / scale
        )

    def cStoreMaxSysInv(self, model, tech_name):
        """Maximum system-wide storage investment cap for RTE study scenarios.

        Mirror of cStoreMinSysInv. Enforces an upper bound on the total power
        capacity of technology ``tech_name`` invested across all buses and all
        planning years.  Setting ``max_mw=0`` completely blocks investment in
        the named technology.

        Only registered when ``data_handler.storage_max_invest`` is not None
        (see ``investment_constraints``).  Indexed over ``STORAGE_MAX_TECHS``.

        Numerical scaling by 1e3 matches ``cStoreMinSysInv`` to keep constraint
        coefficients well-conditioned for the solver.
        """
        pairs = [(b, g) for (b, g) in model.B_G_sto_cand
                 if self._gen_num_to_tech.get(g) == tech_name]
        if not pairs:
            return pm.Constraint.Skip
        scale = 1000.0
        return (
            sum(model.G_inv[b, g, y] / scale
                for (b, g) in pairs
                for y in model.Y)
            <= model.storage_max_mw[tech_name] / scale
        )

    def cResourceByBus(self, model, b, g):
        '''Custom constraint'''
        if (b, g) in self.wind_can_tuple:
            return sum(model.G_inv[b, g, y] for y in model.Y) <= model.wind_max[b]
        elif (b, g) in self.solar_can_tuple:
            return sum(model.G_inv[b, g, y] for y in model.Y) <= model.solar_max[b]
        elif (b, g) in model.B_G_sto_cand:
            return sum(model.G_inv[b, g, y] for y in model.Y) <= model.storage_max[b]
        else:
            return pm.Constraint.Skip
    
    
    '''
    7b.) Cumulative  transmission capacity
    '''

    
    def cTxCapTotalnoDelay(self, model, l, y, y1):
      '''
      Transmission total invested capacity calculation without delays
      '''
      if self.data_handler.trans_expansion is True:
          return model.L_cap_total[l, y] == sum(
              model.LineCap[l, y1]
              for y1 in model.Y1  
              if y1 <= y                          # Filters years <= current year
          )
      else:
          return model.L_cap_total[l, y] == 0
    

    def cTxCapTotalwDelay(self, model, l, y):
        '''
        TODO: Optional constraint
        '''
     
        if np.size(self.data_handler.years) >= model.line_lt[l] and y-model.line_lt[l] in self.data_handler.years:
            # range(model.Y.at(1), y-model.line_lt[l]))
            return model.L_cap_total[l, y] == sum(model.LineCap[l, y1] for y1 in self.data_handler.years[0:np.where(np.array(self.data_handler.years) == y-model.line_lt[l])[0][0]])
        elif np.size(self.data_handler.years) <= model.line_lt[l]:
            return model.L_cap_total[l, y] == 0
        else:
            return pm.Constraint.Skip

    def cTxCapInvMax(self, model, l):
        """
        Enforce candidate line investment capacity
        """
        scale = 1000.0
        return sum(model.LineCap[l, y]/scale for y in model.Y) <= model.line_ex_limit[l]/scale
        

    def cTxCapSystMax(self, model):
        """
        Enforce system-wide transmission investment capacity
        """
        scale = 1000.0
        if self.data_handler.system_wide_tx_expansion_max is not None:
            if self.data_handler.trans_expansion is False:
                return sum(model.LineCap[l, y] for l in model.L for y in model.Y) <= 0
            elif self.data_handler.trans_expansion is True:
                return sum(model.LineCap[l, y]/scale for l in model.L for y in model.Y) <= self.data_handler.system_wide_tx_expansion_max/scale
            else:
                return pm.Constraint.Skip
        else:
            if self.data_handler.trans_expansion is False:
                return sum(model.LineCap[l, y] for l in model.L for y in model.Y) <= 0
            else:
                return pm.Constraint.Skip
            

    def cTechAvail(self, model, b, g, y):
        """
        Ensure technology is not invested before its availability year
        """
        if y < model.G_y_avail[g]:
            return model.G_inv[b, g, y] == 0
        else:
            return pm.Constraint.Skip


    '''
    %%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
    8.) Reliability & Resilience constraints
    %%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
    '''

    def cPRM(self, model, *args):
        """
        Planning reserve margin constraint
        TODO: Add piecewise ELCC or dynamic elcc curves for PRM calculations OR Seasonal ELCC 
        """
        scale = 1000.0

        if self.data_handler.regional_load_growth is not None:
            r, y = args

            return sum(
                model.G_cc[g, y] * model.P_cap_total[b, g, y] / scale
                for (b, g) in model.B_G
                if int(pm.value(model.bus_region[b])) == int(r)
            ) >= ((1 + model.PRM[r, y]) * model.PEAK_REG[r, y]) / scale

        else:
            y = args[0]

            return sum(
                model.G_cc[g, y] * model.P_cap_total[b, g, y] / scale
                for (b, g) in model.B_G
            ) >= ((1 + float(self.data_handler.prm)) * model.PEAK[y]) / scale
        # self.data_handler.scalars.loc['PRM']['Value'])/100
    
    '''
    %%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
    9.) Demand Response & Energy Efficiency - this is a work in progress for later release
    %%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
    '''

    def cDRMax(self, model, b, g, y, s, i):
        """
        Demand response limits
        """
        if s == 3:
            if i in np.arange(24, 144):
                return model.P_gen[b, g, y, s, i] <= 0.1*model.load_full[b, y, s, i]
            else:
                return model.P_gen[b, g, y, s, i] == 0
        else:
            return model.P_gen[b, g, y, s, i] == 0


    def cDRgenMax(self, model, b, g, y, s, i):
        """
        Demand response limits
        TODO: fix constraint
        """
        return model.P_gen[b, g, y, s, i] <= model.P_cap_total[b, g, y]


    def cDRnoAnc(self, model, b, g, y, s, i):
        """
        Demand response limits
        TODO: fix constraint
        """
        return model.P_Reg[b, g, y, s, i] + model.P_Spin[b, g, y, s, i] + model.P_Flex[b, g, y, s, i] == 0


    def cDRopMax(self, model, b, g, y):
        """
        Demand response limits
        TODO: fix constraint
        """
        # Only allowed to use DR in 100 hours per year
        return sum(model.P_gen[b, g, y, s, i] for (s, i) in model.S_I) <= (100/8760)*sum(model.load_full[b, y, s, i] for (s, i) in model.S_I)

    def cDRSystMax(self, model, b, g):
        """
        Demand response limits
        TODO: fix constraint
        """
        return sum(model.G_inv[b, g, y] for y in model.Y) <= 25

    def cDRnoInv(self, model, b, g, y):
        """
        Demand response limits
        TODO: fix constraint and remove hard code
        """
        if b in [3, 4, 5, 6, 7]:
            return model.P_cap_total[b, g, y] == 0
        else:
            return pm.Constraint.Skip
    '''
    %%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
    10.) Objective Function & Cost Breakdown
    %%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
    '''
    
    def cGenInvCostAnnual(self, model, y):
        """
        Define annual generation investment costs
        """
        
        return model.annual_gen_inv_cost[y] == model.CostScale*model.dis_factor[y]*(sum((model.C_g[g, y]+model.G_tx_add[g])*1000*model.G_inv[b, g, y] for (b, g) in model.B_G_can_no_es) +
                                                                    sum((model.C_g_es_pwr[g, y]+model.G_tx_add[g])*1000*model.G_inv[b, g, y] for (b, g) in model.B_G_sto_cand) +
                                                                    sum(model.C_g_es_energy[g, y]*1000*model.Sto_inv[b, g, y] for (b, g) in model.B_G_sto_cand))

    def cNGH2Costconv(self, model, y):
        '''
        Define hydrogen conversion costs
        **Optional cost**
        '''
        
        if y == model.Y.at(-1):
            return model.ng_h2_conv_cost[y] == model.CostScale*model.dis_factor[y]*1200*1000*sum(model.G_inv[b, g, y1] for (b, g) in model.B_G_ng_can for y1 in self.data_handler.years[0:np.where(np.array(self.data_handler.years) == y)[0][0]])
        elif y > model.Y.at(-1):
            return model.ng_h2_conv_cost[y] == model.CostScale*self.dis_factor[y]*1200*1000*sum(model.G_inv[b, g, y] for (b, g) in model.B_G_ng_can)
        else:
            return model.ng_h2_conv_cost[y] == 0

    def cTxInvCostAnnual(self, model, y):
        """
        Define annual transmission investment costs
        """
        
        return model.annual_trans_inv_cost[y] == model.CostScale*model.dis_factor[y]*sum(model.line_cost[l]*model.LineCap[l, y] for l in model.L)


    def cESReplaceCostSum(self, model):
        """
        Total energy storage lifetime costs
        """
        
        if self.data_handler.es_lifetime_cost_option == True:     
            return model.annual_es_replace_cost == sum(model.annual_es_replace_cost_gen[b, g] for (b, g) in model.B_G_sto_cand)
        else:
            return pm.Constraint.Skip
    def cESReplaceCost(self, model, b, g):
        """
        Energy storage lifetime extension costs for each storage device
        """
        
        if self.data_handler.es_lifetime_cost_option == True: 
            if model.G_lifetime[g] < self.data_handler.es_lifetime_extension :
                y1 = self.data_handler.years[-1]
                return model.annual_es_replace_cost_gen[b, g] == model.CostScale*int(self.data_handler.es_lifetime_extension/model.G_lifetime[g])*model.dis_factor[y1]*(sum((model.C_g_es_pwr[g, y]+model.G_tx_add[g])*1000*model.G_inv[b, g, y] for y in model.Y) +
                                                                                                                   sum(model.C_g_es_energy[g, y]*1000*model.Sto_inv[b, g, y] for y in model.Y))
            else:
                return model.annual_es_replace_cost_gen[b, g] == 0
        else:
            return model.annual_es_replace_cost_gen[b, g] == 0
    def cFOMCostAnnual(self, model, y):
        """
        Define annual fixed operating & maintenance costs
        """
        
        if y < model.Y.at(-1):
            return model.annual_fom_cost[y] == model.CostScale*model.year_gap_array[y]*model.dis_factor[y]*sum(model.P_cap_total[b, g, y]*model.G_fom[g] for (b, g) in model.B_G)
        elif y == model.Y.at(-1):
            return model.annual_fom_cost[y] == model.CostScale*model.dis_factor_end_eff[y]*sum(model.P_cap_total[b, g, y]*model.G_fom[g] for (b, g) in model.B_G)

    def cVOMCostAnnual(self, model, y):
        """
        Define annual variable operating & maintenance costs
        """
        
        if y < model.Y.at(-1):
            return model.annual_vom_cost[y] == model.CostScale*model.year_gap_array[y]*model.dis_factor[y]*(sum(model.season_time_weight[s,i]*(model.P_gen[b, g, y, s, i] + model.P_Reg[b, g, y, s, i] + model.P_Spin[b, g, y, s, i] + model.P_Flex[b, g, y, s, i])*model.G_vom[g] for (b, g) in model.B_G for (s, i) in model.S_I)+
                                                                                            sum(model.season_time_weight[s,i]*(model.Pcha[b, g, y, s, i] +model.Pdis[b, g, y, s, i] + model.P_Reg[b, g, y, s, i] + model.P_Spin[b, g, y, s, i] + model.P_Flex[b, g, y, s, i])*model.G_vom[g] for (b, g) in model.B_G_sto for (s, i) in model.S_I))
        elif y == model.Y.at(-1):
            return model.annual_vom_cost[y] == model.CostScale*model.dis_factor_end_eff[y]*(sum(model.season_time_weight[s,i]*(model.P_gen[b, g, y, s, i] + model.P_Reg[b, g, y, s, i] + model.P_Spin[b, g, y, s, i] + model.P_Flex[b, g, y, s, i])*model.G_vom[g] for (b, g) in model.B_G for (s, i) in model.S_I)+
                                                                                sum(model.season_time_weight[s,i]*(model.Pcha[b, g, y, s, i] +model.Pdis[b, g, y, s, i] + model.P_Reg[b, g, y, s, i] + model.P_Spin[b, g, y, s, i] + model.P_Flex[b, g, y, s, i])*model.G_vom[g] for (b, g) in model.B_G_sto for (s, i) in model.S_I))

    def cFuelCostAnnual(self, model, y):
        """
        Define annual fuel costs
        """
        
        if y < model.Y.at(-1):
            return model.annual_fuel_cost[y] == model.CostScale*model.year_gap_array[y]*model.dis_factor[y]*sum(model.season_time_weight[s,i]*(model.P_gen[b, g, y, s, i] + model.P_Reg[b, g, y, s, i] + model.P_Spin[b, g, y, s, i] + model.P_Flex[b, g, y, s, i])*model.G_hr[g]*model.G_fp[g,y] for (b, g) in model.B_G_thermal for (s, i) in model.S_I)
        elif y == model.Y.at(-1):
            return model.annual_fuel_cost[y] == model.CostScale*model.dis_factor_end_eff[y]*sum(model.season_time_weight[s,i]*(model.P_gen[b, g, y, s, i] + model.P_Reg[b, g, y, s, i] + model.P_Spin[b, g, y, s, i] + model.P_Flex[b, g, y, s, i])*model.G_hr[g]*model.G_fp[g,y] for (b, g) in model.B_G_thermal for (s, i) in model.S_I)

    def cLNSCostAnnual(self, model, y):
        """
        Define load shed penalty cost.
        Audit fix: dis_factor[y] added to match the discounting convention used
        by all other operating cost constraints (cFOMCostAnnual, cVOMCostAnnual,
        cFuelCostAnnual, cLLCurtCost).  Previously only year_gap_array was applied,
        causing LNS costs in later planning years to be over-weighted by ~2.5x
        relative to investment and operating costs expressed in present-value terms.
        """
        lns_sum = sum(
            model.season_time_weight[s, i] * model.LNS[b, y, s, i]
            * 100 * float(self.data_handler.voll)
            for b in model.B for (s, i) in model.S_I
        )
        if y < model.Y.at(-1):
            return model.annual_ls_cost[y] == (
                model.CostScale * model.year_gap_array[y] * model.dis_factor[y] * lns_sum
            )
        elif y == model.Y.at(-1):
            return model.annual_ls_cost[y] == (
                model.CostScale * model.dis_factor_end_eff[y] * lns_sum
            )
    def cITCAnnual(self, model, y):
        """
        Define investment tax credit incentives
        """
        
        if self.data_handler.tax_credits_option == True:
            if y <= self.tax_credit_end_year:
                return model.annual_itc[y] == model.CostScale*model.dis_factor[y]*(sum(model.G_itc[g]*model.C_g[g, y]*1000*model.G_inv[b, g, y] for (b, g) in model.B_G_ren_can)+sum(model.G_itc[g]*model.C_g_es_pwr[g, y]*1000*model.G_inv[b, g, y] for (b, g) in model.B_G_sto_cand) +
                                                                       sum(model.G_itc[g]*model.C_g_es_energy[g, y]*1000*model.Sto_inv[b, g, y] for (b, g) in model.B_G_sto_cand))
            else:
                return model.annual_itc[y] == 0
        else:
            return model.annual_itc[y] == 0

    def cPTCAnnual(self, model, y):
        """
        Define production tax credit incentives
        """
        
        if self.data_handler.tax_credits_option == True:
            return model.annual_ptc[y] == model.CostScale*model.year_gap_array[y]*model.dis_factor[y]*sum(model.season_time_weight[s,i]*(model.P_gen[b, g, y, s, i])*model.G_ptc[g] for (b, g) in model.B_G_ren_can for (s, i) in model.S_I)
        else:
            return model.annual_ptc[y] == 0
        
    def cLLCurtCost(self, model, y):
        '''
        Define large load curtailment costs.
        Bug fix: dis_factor[y] now applied consistently with all other cost
        constraints (previously only year_gap_array was applied, causing
        curtailment costs to be over-weighted in later planning years).
        '''
        if not self.data_handler.large_load_option:
            return model.annual_ll_curt_cost[y] == 0.0
        curt_sum = sum(
            model.season_time_weight[s, i] * model.LL_Curt[b, y, s, i] * 200
            for b in model.B_LL for (s, i) in model.S_I
        )
        if y < model.Y.at(-1):
            return model.annual_ll_curt_cost[y] == \
                model.CostScale * model.year_gap_array[y] * model.dis_factor[y] * curt_sum
        elif y == model.Y.at(-1):
            return model.annual_ll_curt_cost[y] == \
                model.CostScale * model.dis_factor_end_eff[y] * curt_sum

    def cLLGenInvCostAnnual(self, model, y):
        '''
        Annual BTM generation investment cost.
        Covers co-located NG, BESS (power + energy), Solar, and Wind candidates
        at declared large-load buses (B_G_LL / B_G_LL_sto).
        Mirrors cGenInvCostAnnual restricted to LL sets.
        Grid investment = annual_gen_inv_cost[y] - annual_ll_gen_inv_cost[y].
        '''
        ll_no_es = [(b, g) for (b, g) in model.B_G_can_no_es
                    if (b, g) in model.B_G_LL]
        ll_sto   = list(model.B_G_LL_sto)
        return model.annual_ll_gen_inv_cost[y] == \
            model.CostScale * model.dis_factor[y] * (
                sum((model.C_g[g, y] + model.G_tx_add[g]) * 1000 * model.G_inv[b, g, y]
                    for (b, g) in ll_no_es)
                + sum((model.C_g_es_pwr[g, y] + model.G_tx_add[g]) * 1000 * model.G_inv[b, g, y]
                      for (b, g) in ll_sto)
                + sum(model.C_g_es_energy[g, y] * 1000 * model.Sto_inv[b, g, y]
                      for (b, g) in ll_sto)
            )

    def cLLOpsCostAnnual(self, model, y):
        '''
        Annual BTM operational cost.
        Includes:
          FOM  — all LL gens (B_G_LL):         P_cap_total × G_fom
          VOM  — LL NG (B_G_LL_ng, P_gen path) + LL BESS (B_G_LL_sto, Pcha/Pdis path)
          Fuel — LL NG (B_G_LL_ng):             P_gen × G_hr × G_fp
        P_Reg/P_Spin/P_Flex for LL gens are zero (cLLNoReserve) so their
        inclusion in VOM/Fuel sums is correct but numerically zero.
        Grid ops = (annual_fom_cost + annual_vom_cost + annual_fuel_cost)[y]
                   - annual_ll_ops_cost[y].
        '''
        fom_sum = sum(
            model.P_cap_total[b, g, y] * model.G_fom[g]
            for (b, g) in model.B_G_LL
        )
        vom_ng_sum = sum(
            model.season_time_weight[s, i] * (
                model.P_gen[b, g, y, s, i] + model.P_Reg[b, g, y, s, i] +
                model.P_Spin[b, g, y, s, i] + model.P_Flex[b, g, y, s, i]
            ) * model.G_vom[g]
            for (b, g) in model.B_G_LL_ng for (s, i) in model.S_I
        )
        vom_sto_sum = sum(
            model.season_time_weight[s, i] * (
                model.Pcha[b, g, y, s, i] + model.Pdis[b, g, y, s, i] +
                model.P_Reg[b, g, y, s, i] + model.P_Spin[b, g, y, s, i] +
                model.P_Flex[b, g, y, s, i]
            ) * model.G_vom[g]
            for (b, g) in model.B_G_LL_sto for (s, i) in model.S_I
        )
        fuel_sum = sum(
            model.season_time_weight[s, i] * (
                model.P_gen[b, g, y, s, i] + model.P_Reg[b, g, y, s, i] +
                model.P_Spin[b, g, y, s, i] + model.P_Flex[b, g, y, s, i]
            ) * model.G_hr[g] * model.G_fp[g, y]
            for (b, g) in model.B_G_LL_ng for (s, i) in model.S_I
        )
        ops_sum = fom_sum + vom_ng_sum + vom_sto_sum + fuel_sum
        if y < model.Y.at(-1):
            return model.annual_ll_ops_cost[y] == \
                model.CostScale * model.year_gap_array[y] * model.dis_factor[y] * ops_sum
        elif y == model.Y.at(-1):
            return model.annual_ll_ops_cost[y] == \
                model.CostScale * model.dis_factor_end_eff[y] * ops_sum

    def cTotalCostAnnual(self, model, y):
        """
        Define total annual costs
        """
        return model.annual_total_cost[y] == model.annual_gen_inv_cost[y]+ model.annual_trans_inv_cost[y] + model.annual_fom_cost[y] + model.annual_vom_cost[y] + model.annual_fuel_cost[y] + model.annual_ls_cost[y]-model.annual_itc[y]-model.annual_ptc[y]+model.ng_h2_conv_cost[y]+model.annual_ll_curt_cost[y]

    def cOBJ(self, model):
        """
        Define objective function to mimimize
        """
        scale_factor = 1
        return (sum(model.annual_total_cost[y] for y in model.Y)+model.annual_es_replace_cost)/scale_factor

    
    
    
