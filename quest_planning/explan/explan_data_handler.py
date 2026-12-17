# -*- coding: utf-8 -*-
"""
QuESt Planning - explan data handler used to process input data for the optimization model
Authors: C. Newlun and W. Olis
""" 

import pandas as pd
import numpy as np
import datetime
from datetime import date
import logging
import calendar
import matplotlib.dates as mdates
from sklearn.cluster import KMeans
import os
#import plotly.graph_objects as go

from quest_planning.explan.explan_results_viewer import ExplanResultsViewer


class ExplanDataHandler():

    def __init__(self):
        self.block_selection = None
        self.tx_model = None
        self.trans_expansion = None
        self.load_growth = 1.5#None - Default value
        self.load_base_year = None
        self.load_forecast = None
        self.es_cost = None
        self.ldes_switch = False
        self.data_ls = None
        self.index = None#self.data_ls.index
        
        self.data_file = None
        
        self.load_data = None
        self.scalars = None
        self.tech_nums = None
        self.load_blocks = None
        self.load_blocks_ll = {}
        self.system_peak = None
        self.hour_duration = None
        self.season_time_duration = None
        self.dt_info = None
        self.season_map = None
        # Repr_Weeks_Chrono_Linked options (set_repr_weeks_chrono) and the
        # selection it produces (construct_load_blocks).
        self.repr_weeks_chrono = {'method': 'medoid', 'energy_tol': 0.03, 'tol_step': 0.01}
        self.repr_weeks_chrono_dates = None
        self.repr_weeks_chrono_dt = None
        self.repr_weeks_chrono_weights = None
        self.repr_weeks_chrono_load_scale = None
        self.year_gap = None
        self.discount_rate = None
        self.base_currency_year = None
        self.reserves_option = None
        
        self.S = None
        self.start_year = None
        self.end_year = None
        self.start_hr = None
        self.end_hr = None
        self.last_hr = None
        self.first_hr = None

        self.solver = None
        self.rps_schedule = None
        self.rps_policy = False
        self.co2_policy = False
        self.co2_intensity_policy = False
        self.scenario = None
        
        self.years = None
        self.year_gap_array = None
        
        self.tech_categories=None
        
        #investment limits - system wide - default is none
        self.system_wide_wind_max = None
   
        self.system_wide_solar_max = None
        
        self.system_wide_gas_max = None
   
        self.system_wide_tx_expansion_max = None

        # DC power flow reference bus and angle limits (set_dc_power_flow_options); previous hardcoded values
        self.slack_bus = 113
        self.dc_angle_diff_limit_deg = 30.0
        self.dc_bus_angle_limit_deg = 60.0

        
        
        #Default values - if not changed in config file or missing
        self.load_growth = 1.5
        self.voll = 100000
        self.prm = 0.2
        self.prm_option = True  # register cPRM (planning reserve margin); see set_prm_option
        self.reg_res_req = 0.01
        self.spin_res_req = 0.03
        self.flex_res_req = 0.04
        self.soc_min = 0.2
        self.soc_max = 0.8
        self.ini_level = 0.5
        self.terminal_level = 0.5
        self.es_degradation = 0.03#annual degradation of ES technologies
        self.end_effects = 10
        self.tax_credit_end_year = 2032
        self.mva_base = 100
        # Custom retirement years - if user desires custom retirement schedule
        self.custom_retirement = False
        self.ng_retirement_year = None
        self.coal_retirement_year = None
        self.nuclear_retirement_year = None
        self.oil_retirement_year = None
        # Optional per-technology retirement-year override {Tech: year}; applied to
        # gen.csv RetYr in get_data(). None = use gen.csv as-is.
        self.retirement_year_override = None

        #modeling options - default options
        self.reserves_option = True
        self.tax_credits_option = False
        self.es_lifetime_cost_option = False
        self.es_lifetime_extension = 50
        self.large_load_option = False
        self.large_load_flex = False
        self.ll_load_growth = 0.0 #Default for now
        self.ll_self_sufficiency = 0.0 #Default: no self-sufficiency requirement
        self.ll_curt_max_frac = 0.25 #Default: 25% hourly curtailment cap
        # Workload shifting (EC/ED scenarios)
        # When enabled, the optimizer may defer DC demand within each 24-hour
        # representative-day window, subject to a per-site, per-season energy
        # budget of ws_gamma * seasonal_DC_energy.  Cross-day and cross-season
        # shifting is NOT modelled (consistent with the independent-day BESS SOC
        # treatment in repr_3days_season).
        self.enable_workload_shifting = False  # disabled by default
        self.ws_gamma = 0.10                   # max shiftable fraction of seasonal energy

        self.mva_base = 100
        
        self.resource_bus_limit_dict = None

        # Minimum system-wide storage investment by technology (RTE study).
        # None disables the constraint.  When set, must be a list of dicts:
        #   [{tech: 'Flow_Cand', min_mw: 500}, ...]
        self.storage_min_invest = None

        # Maximum system-wide storage investment by technology (RTE study).
        # None disables the constraint.  When set, must be a list of dicts:
        #   [{tech: 'Flow_Cand', max_mw: 0}, ...]
        self.storage_max_invest = None

        # Per-technology RTE overrides loaded from YAML rte_override key (E3 sweep).
        # None disables all overrides.  When set, must be a list of dicts:
        #   [{'tech': 'REF_X_Cand', 'rte': 0.70}, ...]
        self.rte_override = None

        # Drop units with Cap = 0 and no allowed investment (see _prune_inactive_units).
        self.prune_inactive_units = False

        # Per-technology storage CAPEX override (power $/kW and/or energy $/kWh,
        # all years); see set_storage_capex_override().  None = use capex_es*.csv as-is.
        self.storage_capex_override = None


    '''Functions to connect data_handler to front-end and define scalar values'''
    '''The following functions are connected to the GUI'''
    
    def set_data_ls_index(self,data_ls):
        if data_ls is not None:
            self.data_ls = data_ls
            self.index = self.data_ls.index
        else:
            self.data_ls = ['branch', 'bus', 'cap_cred', 'capex_es', 'capex_h_es', 'capex_l_es',
                             'capex_tech', 'fuel', 'gen_viz', 'gen',
                             'load', 'policy', 'prm', 'scalars', 'solar_cand', 'solar', 
                             'storage', 'tech', 'wind_cand', 'wind']#'disfact',
            
            self.index = self.data_ls.index
            
    def set_start_year(self, year):
        """Set the start year of the simulation period"""
        self.start_year = year

    def set_end_year(self, year):
        """Set the end year of the simulation period"""
        self.end_year = year

    def set_year_gap(self, value):
        """Set the year gap of the simulation period"""
        self.year_gap = value
    
    def set_years_hours(self,years):
        '''Define years and year gap'''
        #self.years = [year for year in range(
            #self.start_year, self.end_year+1, self.year_gap)]
        self.years = years
        year_gap_array = []
        for i in range(len(years)):
            if i==0:
                dif = 1
                year_gap_array.append(dif)
            else:
                dif = years[i]-years[i-1]
                year_gap_array.append(dif)
            '''
            if i<len(years)-1:
                dif = years[i+1]-years[i]
                year_gap_array.append(dif)
            else:
                dif = 1
                year_gap_array.append(dif)
            '''
                
        self.year_gap_array = year_gap_array

    def set_tx_model(self, value):
        """Set the transmission model type"""
        if value == "Transportation (Pipe & Bubble)":
            v= 'Transportation'
            self.tx_model = v
        elif value == 'Copper Sheet':
            v = 'copper_sheet'
            self.tx_model = v
        else:
            self.tx_model = value
            
    def set_load_profile(self, value):
        """Set the load profile selection"""
        self.load_forecast = value

    def set_capacity_credits(self, value):
        "Set time-varying capacity credits"
        self.varying_CC_mode = value
          
    def set_es_cost(self,value):
        """Set the capital cost trend for energy storage"""
        self.es_cost = value
    
    def set_scenario(self,value):
        """Set the scenario name"""
        self.scenario = value
    
    def set_block_selection(self, value):
        """Set the block selection type"""
        #print(value)
        self.block_selection = value
        
        if self.block_selection.lower() == 'Full_year'.lower() or self.block_selection.lower() == 'Full_year_MY'.lower():
            self.M = 8760
        elif self.block_selection.lower() == 'Peak_Day'.lower():
            self.M = 24
        elif self.block_selection.lower() == 'Seasonal_blocks'.lower():
            self.M = 5
        elif self.block_selection.lower() == 'Repr_3Days_Season'.lower():
            self.M = 72
        elif self.block_selection.lower() == 'Repr_3Days_Season_Linked'.lower():
            # Same within-season resolution as Repr_3Days_Season (M=72, 3 days × 24h).
            # Adds cross-season SOC linking for LDES storage so that energy charged
            # in one season can be discharged in a later season (seasonal arbitrage).
            # Non-LDES storage uses the same independent daily-reset as Repr_3Days_Season.
            self.M = 72
        elif self.block_selection.lower() in ('repr_weeks', 'repr_weeks_linked'):
            # 4 seasonal average weeks + 1 peak week, 168 h each.
            # Repr_Weeks_Linked adds cross-season LDES SOC linking (same
            # formulation as Repr_3Days_Season_Linked).
            self.M = 168
        elif self.block_selection.lower() == 'repr_weeks_chrono_linked':
            # 4 real (chronological) weeks, one per season, + 1 peak week,
            # 168 h each; same SOC formulation as Repr_Weeks_Linked.
            self.M = 168
        else:
            self.M = 168
    
    def set_discount_rate(self,value):
        """Set the discount rate"""
        self.discount_rate = value
    
    def set_base_currency_year(self,value):
        """Set base currency year"""
        self.base_currency_year = value
    
    def set_transmission_expansion(self, value):
        """Set the transmission expansion type"""
        
        #if value == "Transportation (Pipe & Bubble)":
            #v= 'Transportation'
        if value:#.lower() == "No":
            self.trans_expansion = True
        else:
            self.trans_expansion = False
    
    def set_rps_schedule(self, value,option):
        """Set the RPS schedule - GUI Only"""

        if option == 'Create New...':
            for year in value:
                self.load_data[self.index('policy')]['RPS'].loc[self.load_data[self.index('policy')]['Years'] == year] = float(value[year])/100
    
                #if value[year] is not None:
                 #   self.load_data[self.index('policy')]['RPS'].loc[self.load_data[self.index('policy')]['Years'] == year] = float(value[year])/100
                #else:
                #    print("no value")
        else:#do nothing - default
            pass
    
    def set_capital_cost_trend(self, value):
        """Set the capital cost trend for energy storage"""
        if value == "Moderate":
            self.es_cost = "Base"
        else:
            self.es_cost = value
    
    def set_retirements(self, value):
        """Set the retirement selections - GUI Only"""
        for gen in value:
            self.load_data[self.index('gen')]['RetYr'].loc[self.load_data[self.index('gen')]['Gen_name'] == gen] = int(value[gen])
    
    def set_system_name(self,value):
        self.system = value
        print(self.system)
        
    def set_solver(self, value):
        """Set the optimization solver"""
        self.solver = value.lower()

    # Old version
    # '''The following methods are currently for the input.yaml file only'''
    # def set_load_growth(self,value):
    #     """Set the annual load growth used if a full load forecast is not uploaded"""
    #     self.load_growth = float(value)/100

    #To include regional_load_growth
    def set_load_growth(self, load_growth_value, regional_load_growth_option=False, regional_growth_list=None):
        """Configure load growth using system-wide or regional method"""
        if regional_load_growth_option:
            self.regional_load_growth = {}
            for entry in regional_growth_list or []:
                region = entry.get("region")
                growth = entry.get("growth")
                if region is not None and growth is not None:
                    self.regional_load_growth[int(region)] = float(growth) / 100
            self.load_growth = None
        else:
            self.load_growth = float(load_growth_value) / 100
            self.regional_load_growth = None

    def set_load_base_year(self, value):
        """Set the anchor year for load growth compounding.

        The growth multiplier applied to raw load data is
        ``(1 + load_growth) ** (y - load_base_year)`` for each planning
        year *y*.  When *value* is ``None`` (the default for configs that
        do not specify the parameter), the anchor is deferred to
        ``self.years[0]`` at the point of use, preserving pre-existing
        behaviour for all configs that omit this key.

        Parameters
        ----------
        value : int or None
            Calendar year to anchor growth from, e.g. 2026.  Pass
            ``None`` to use ``self.years[0]`` as the anchor (legacy
            behaviour).
        """
        self.load_base_year = int(value) if value is not None else None

    def set_repr_weeks_chrono(self, value):
        """Set the options of the Repr_Weeks_Chrono_Linked block.

        Parameters
        ----------
        value : dict or None
            YAML block ``repr_weeks_chrono``.  Keys (all optional):

            - ``method`` : str, ``'medoid'`` (the only method).
            - ``energy_tol`` : float >= 0, initial tolerance on the
              seasonal wind, solar and load energy of the chosen week
              (default 0.03).
            - ``tol_step`` : float > 0, tolerance increment used when no
              week satisfies the tolerance (default 0.01).

            ``None`` keeps the defaults.  Unknown keys or values raise
            ``ValueError``.  Must be called after ``set_block_selection``;
            a warning is logged when options are given for another block.
        """
        opts = {'method': 'medoid', 'energy_tol': 0.03, 'tol_step': 0.01}
        if value is not None:
            if not isinstance(value, dict):
                raise ValueError(f'repr_weeks_chrono must be a mapping, got {value!r}')
            unknown = set(value) - set(opts)
            if unknown:
                raise ValueError(f'repr_weeks_chrono: unknown key(s) {sorted(unknown)}; '
                                 f'allowed {sorted(opts)}')
            opts.update(value)
            if str(opts['method']).lower() != 'medoid':
                raise ValueError(f"repr_weeks_chrono.method must be 'medoid', got {opts['method']!r}")
            opts['method'] = 'medoid'
            opts['energy_tol'] = float(opts['energy_tol'])
            opts['tol_step'] = float(opts['tol_step'])
            if opts['energy_tol'] < 0 or opts['tol_step'] <= 0:
                raise ValueError('repr_weeks_chrono: energy_tol must be >= 0 and tol_step > 0, '
                                 f"got {opts['energy_tol']}, {opts['tol_step']}")
            if str(getattr(self, 'block_selection', '')).lower() != 'repr_weeks_chrono_linked':
                logging.warning('repr_weeks_chrono is set but block_selection is %s; the options are ignored.',
                                getattr(self, 'block_selection', None))
        self.repr_weeks_chrono = opts

    def _select_chrono_weeks(self, load_df):
        """Select one real week per season for Repr_Weeks_Chrono_Linked.

        Candidates are all 7-day windows of consecutive days that lie inside
        one contiguous segment of season s (months 12,1,2 / 3-5 / 6-8 / 9-11;
        season 1 is two segments, Jan-Feb and Dec, and no window wraps the
        year end), with every day as a start, excluding the 7 peak-week days.

        Features per hour (each divided by its annual standard deviation):
        system load, mean wind_cand CF, mean solar_cand CF (units in
        ``tech_nums``).  Each candidate is the 168 x 3 feature vector x_w.

        With n_s = (days of season s, excluding peak-week days) / 7, a week is
        eligible at tolerance tol if, for f in {load, wind, solar},

            |n_s * E_f(w) / E_f(season s) - 1| <= tol.

        tol starts at ``energy_tol`` and increases by ``tol_step`` until at
        least one week is eligible.  The chosen week is the eligible week
        nearest the mean of all candidates, argmin_w ||x_w - mean(x)||^2
        (the medoid for squared Euclidean distance).

        Parameters
        ----------
        load_df : DataFrame
            Base-year load with 'datetime', 'day' (date) and the load column.

        Returns
        -------
        dict
            {s: (list of 7 dates, n_s, tol used, number eligible)} for s = 1..4.
        """
        seasons = [1, 1, 2, 2, 2, 3, 3, 3, 4, 4, 4, 1]
        month_to_season = dict(zip(range(1, 13), seasons))
        ldf = load_df.sort_values('datetime')
        ts = pd.DatetimeIndex(ldf['datetime'])
        L = ldf[self.load_forecast].to_numpy(dtype=float)

        def cf(index_name, tech_type):
            df = self.load_data[self.index(index_name)].copy()
            df['_dt'] = pd.to_datetime(df['datetime'], format='mixed')
            df = df.set_index('_dt')
            df.columns = [str(c) for c in df.columns]
            cols = [str(int(g)) for g in self.tech_nums[tech_type]]
            missing = [c for c in cols if c not in df.columns]
            if missing:
                raise ValueError(f'{index_name}.csv has no profile column for Gen_num(s) {missing}')
            if not cols:
                return None
            s = df[cols].astype(float).mean(axis=1)
            s = s.reindex(ts)
            if s.isna().any():
                raise ValueError(f'{index_name}.csv is missing {int(s.isna().sum())} load hours')
            return s.to_numpy()

        feats = {'load': L}
        for name, idx_name, tt in (('wind', 'wind_cand', 'wind_can'), ('solar', 'solar_cand', 'upv_can')):
            v = cf(idx_name, tt)
            if v is not None:
                feats[name] = v
        scale = {k: (v.std() if v.std() > 0 else 1.0) for k, v in feats.items()}

        day_hours = {}
        for h, d in enumerate(ts.date):
            day_hours.setdefault(d, []).append(h)
        peak = set(self.repr_weeks_peak_dates)
        tol0, step = self.repr_weeks_chrono['energy_tol'], self.repr_weeks_chrono['tol_step']
        chosen = {}
        for s in (1, 2, 3, 4):
            days = sorted(d for d in day_hours if month_to_season[d.month] == s and d not in peak)
            if len(days) < 7:
                raise ValueError(f'Repr_Weeks_Chrono_Linked: season {s} has {len(days)} days (< 7)')
            bad = [d for d in days if len(day_hours[d]) != 24]
            if bad:
                raise ValueError(f'Repr_Weeks_Chrono_Linked: days without 24 hours in season {s}: {bad[:3]}')
            segs, cur = [], [days[0]]
            for a, b in zip(days, days[1:]):
                if (b - a).days == 1:
                    cur.append(b)
                else:
                    segs.append(cur)
                    cur = [b]
            segs.append(cur)
            cands = [seg[k:k + 7] for seg in segs for k in range(len(seg) - 6)]
            if not cands:
                raise ValueError(f'Repr_Weeks_Chrono_Linked: season {s} has no 7-day window')
            hrs = [np.concatenate([day_hours[d] for d in c]) for c in cands]
            s_hrs = np.concatenate([day_hours[d] for d in days])
            n_s = len(days) / 7.0
            X = np.array([np.concatenate([feats[k][h] / scale[k] for k in feats]) for h in hrs])
            dist = ((X - X.mean(axis=0)) ** 2).sum(axis=1)
            err = np.max([[abs(n_s * feats[k][h].sum() / feats[k][s_hrs].sum() - 1) for h in hrs]
                          for k in feats], axis=0)
            k = 0
            while not np.any(err <= tol0 + k * step + 1e-12):
                k += 1
            tol = tol0 + k * step
            ok = err <= tol + 1e-12
            idx = int(np.argmin(np.where(ok, dist, np.inf)))
            chosen[s] = (cands[idx], n_s, tol, int(ok.sum()))
            print(f'Repr_Weeks_Chrono_Linked season {s}: week {cands[idx][0]} to {cands[idx][-1]} '
                  f'({len(cands)} candidates, {int(ok.sum())} eligible at energy tolerance {tol:.2f}), '
                  f'n_s = {n_s:.4f}')
        return chosen

    def set_ldes_switch(self,value):
        """Set the ldes_switch"""
        self.ldes_switch = value
    
    def set_end_effects(self,value):
        '''Set end effects'''
        self.end_effects = value
    
    def set_voll(self,value):
        '''Set the value of lost load'''
        self.voll = value
    
    def set_mva_base(self,value):
        '''Set mva base'''
        self.mva_base = value

    def set_dc_power_flow_options(self, slack_bus=None, angle_diff_limit_deg=None, bus_angle_limit_deg=None):
        '''
        Set the DC power flow reference bus and angle limits (used only when tx_model == 'dc').

        Parameters
        ----------
        slack_bus : int or None
            Bus_number whose angle is fixed to 0. None keeps the previous default (113).
        angle_diff_limit_deg : float or None
            Limit on |theta_from - theta_to| for every line, in degrees (cThetaDiffMax/Min).
            None keeps the previous default (30 deg = pi/6).
        bus_angle_limit_deg : float or None
            Bound on |theta| of every bus relative to the slack bus, in degrees.
            None keeps the previous default (60 deg = pi/3).
        '''
        self.slack_bus = 113 if slack_bus is None else int(slack_bus)
        self.dc_angle_diff_limit_deg = 30.0 if angle_diff_limit_deg is None else float(angle_diff_limit_deg)
        self.dc_bus_angle_limit_deg = 60.0 if bus_angle_limit_deg is None else float(bus_angle_limit_deg)
        for name, v in (('dc_angle_diff_limit_deg', self.dc_angle_diff_limit_deg),
                        ('dc_bus_angle_limit_deg', self.dc_bus_angle_limit_deg)):
            if not 0 < v <= 180:
                raise ValueError(f'{name} must be in (0, 180] degrees; got {v}')

    def set_co2_policy(self,value):
        '''Enforce co2 policy'''
        self.co2_policy = value

    def set_rps_policy(self,value):
        '''Enforce rps policy'''
        self.rps_policy = value
    
    def set_co2_intensity_policy(self,value):
        '''Enforce co2 policy'''
        self.co2_intensity_policy = value
         
    def set_reserves_option(self,value):
        self.reserves_option = value
    
    def set_reserve_params(self,prm,reg_res_req,spin_res_req,flex_res_req):
        '''Set reserves requirements (Convert to percent)'''
        self.reg_res_req = float(reg_res_req)/100
        self.spin_res_req = float(spin_res_req)/100
        self.flex_res_req = float(flex_res_req)/100

    def set_prm(self, prm_value, regional_load_growth_option=False):
        '''Configure PRM using system-wide or regional method'''
        if regional_load_growth_option:
            # Regional PRM → comes from CSV
            self.prm = None
        else:
            # System-wide PRM from config
            self.prm = float(prm_value) / 100

    def set_prm_option(self, value):
        '''Enable (True, default) or disable (False) the planning reserve margin
        constraint cPRM. False gives an energy-only adequacy case.'''
        self.prm_option = bool(value)
    
    def set_custom_retirement_years(self,custom_retirement,ng_retirement_year,coal_retirement_year,nuclear_retirement_year,oil_retirement_year):
        '''
        Sets custom retirement options based on fuel type
        Parameters
        ----------
        custom_retirement : Custom retirement option TRUE or FALSE
        ng_retirement_year : Retirement year of natural gas
        coal_retirement_year : Retirement year of coal
        nuclear_retirement_year : Retirement year of nuclear
        oil_retirement_year : Retirement year of oil
        '''
        self.custom_retirement = custom_retirement
        self.ng_retirement_year = ng_retirement_year #None if ng_retirement_year.lower() == 'none' else ng_retirement_year
        self.coal_retirement_year = coal_retirement_year #None if coal_retirement_year.lower() == 'none' else coal_retirement_year
        self.nuclear_retirement_year =nuclear_retirement_year # None if nuclear_retirement_year.lower() == 'none' else nuclear_retirement_year
        self.oil_retirement_year = oil_retirement_year #None if oil_retirement_year.lower() == 'none' else oil_retirement_year

    def set_retirement_year_override(self, value):
        '''
        Set a per-technology retirement-year override for existing units.

        Parameters
        ----------
        value : dict or None
            Mapping ``{Tech: year}``, e.g. ``{'Coal': 2050, 'Gas_CT': 2045}``.
            In get_data(), every gen.csv row with that Tech has RetYr replaced
            by ``year``, so cRetirements, cThermMin, the results viewer and the
            PCM exporter all see the same retirement year. RetCap is unchanged
            (the retired amount is still gen.csv RetCap). None or empty = no
            override.
        '''
        if not value:
            self.retirement_year_override = None
            return
        if not isinstance(value, dict):
            raise ValueError("retirement_year_override must be a mapping {Tech: year}")
        self.retirement_year_override = {str(k): int(v) for k, v in value.items()}

    def _apply_retirement_year_override(self):
        '''Apply retirement_year_override to gen.csv RetYr (called from get_data()).'''
        if not self.retirement_year_override:
            return
        gen = self.load_data[self.index('gen')]
        for tech, year in self.retirement_year_override.items():
            mask = gen['Tech'] == tech
            if not mask.any():
                raise ValueError(f"retirement_year_override: no gen.csv rows with Tech '{tech}'")
            partial = gen.loc[mask & (gen['RetCap'] < gen['Cap']), 'Gen_name'].tolist()
            if partial:
                logging.warning(f"retirement_year_override: {tech} units with RetCap < Cap "
                                f"(only RetCap retires): {partial}")
            gen.loc[mask, 'RetYr'] = year
            logging.info(f"retirement_year_override: {tech} RetYr -> {year} ({int(mask.sum())} units)")
            print(f"retirement_year_override: {tech} RetYr -> {year} ({int(mask.sum())} units)")

    def set_tax_credits_option(self,value):
        '''Set option to enforce tax credits'''
        
        self.tax_credits_option = value
    def set_tax_credit_end_year(self,value):
        '''Set tax credit end year'''
        self.tax_credit_end_year = value
         
    def set_es_lifetime_cost_option(self,value):
        '''Set option to evaluate ES lifetime extension (replacement) cost'''
        self.es_lifetime_cost_option = value
    def set_es_lifetime_extension(self,value):
        '''Set number of years to asses lifetime extension of new ES assets'''
        self.es_lifetime_extension = value
            
    def set_system_wide_wind_max(self,value):
        '''Set system-wide maximum wind investment'''
        if value == 'Default':
            v = None
            self.system_wide_wind_max = v
        else:
            self.system_wide_wind_max = value
    def set_system_wide_solar_max(self,value):
        '''Set system-wide maximum solar investment'''
        if value == 'Default':
            v = None
            self.system_wide_solar_max = v
        else:
            self.system_wide_solar_max = value
    def set_system_wide_tx_expansion_max(self,value):
        '''Set system wide maximum transmission expansion'''
        if value == 'Default':
            v = None
            self.system_wide_tx_expansion_max = v
        else:
            self.system_wide_tx_expansion_max = value
    
    def set_system_wide_gas_max(self,value):
        '''Set system-wide maximum gas expansion'''
        if value == 'Default':
            v = None
            self.system_wide_gas_max = v
        else:
            self.system_wide_gas_max = value
    
    def set_es_soc_min_max(self, soc_min, soc_max, ini_level, terminal_level=None):
        '''Set ES SOC minimum, maximum, initial level, and terminal level.

        Parameters
        ----------
        soc_min : float
            Minimum SOC as a percentage (e.g. 20 for 20%).
        soc_max : float
            Maximum SOC as a percentage (e.g. 80 for 80%).
        ini_level : float
            Start-of-period SOC reset level as a percentage (e.g. 0 for 0%).
        terminal_level : float or None
            End-of-period SOC lower bound as a percentage (e.g. 50 for 50%).
            When None (default), falls back to ini_level to preserve existing
            behaviour for all configs that do not specify this parameter.
        '''
        self.soc_min = soc_min/100
        self.soc_max = soc_max/100
        self.ini_level = ini_level/100
        self.terminal_level = (ini_level if terminal_level is None else terminal_level) / 100
    
    def set_resource_bus_limits(self,d):
        self.resource_bus_limit_dict = d

    def set_storage_min_invest(self, value):
        """Set minimum system-wide storage investment floors for the RTE study.

        Parameters
        ----------
        value : list of dict or None
            Each dict must have the keys ``tech`` (str, e.g. 'Flow_Cand') and
            ``min_mw`` (float).  Pass ``None`` to disable the constraint.
        """
        self.storage_min_invest = value

    def set_storage_max_invest(self, value):
        """Set per-technology system-wide maximum power investment cap.

        Mirror of set_storage_min_invest(). When specified in YAML as a list
        of {tech, max_mw} dicts, the optimizer cannot invest more than max_mw
        of total power capacity (summed across all buses and all years) in the
        named technology.  Setting max_mw=0 completely blocks investment.

        Parameters
        ----------
        value : list of dict or None
            Each dict must have keys 'tech' (str) and 'max_mw' (numeric).
            Pass None (or omit from YAML) to impose no ceiling.
        """
        self.storage_max_invest = value

    def set_prune_inactive_units(self, value):
        """Enable removal of units that can never hold capacity.

        Parameters
        ----------
        value : bool or None
            When True, get_data() drops every gen.csv row with Cap == 0 whose
            investment is impossible (CandCap == 0, or its Tech has
            ``max_mw: 0`` in storage_max_invest).  Large-load and DR techs are
            never pruned.  Matching storage.csv and fuel.csv rows are dropped
            so all G-indexed Params stay consistent.  Default False (no change).
        """
        self.prune_inactive_units = bool(value)

    def _prune_inactive_units(self):
        '''Drop units that are fixed at zero capacity (called from get_data()).

        A pruned unit has P_cap = 0 and G_inv <= 0, so every variable indexed
        by it is fixed at 0 in the full model; removing it does not change the
        feasible set of the remaining variables or the objective.
        '''
        if not getattr(self, 'prune_inactive_units', False):
            return
        gen = self.load_data[self.index('gen')]
        blocked = {item['tech'] for item in (self.storage_max_invest or [])
                   if float(item['max_mw']) == 0}
        protected = {'Gas_LL_Cand', 'Li_Ion_Cand_LL_Cand', 'Solar_LL_Cand',
                     'Wind_LL_Cand', 'DR_Cand'}
        no_invest = (gen['CandCap'].fillna(0) == 0) | gen['Tech'].isin(blocked)
        prune = (gen['Cap'].fillna(0) == 0) & no_invest & ~gen['Tech'].isin(protected)
        pruned_nums = set(gen.loc[prune, 'Gen_num'].astype(int))
        self.load_data[self.index('gen')] = gen.loc[~prune].reset_index(drop=True)
        for key in ('storage', 'fuel'):
            df = self.load_data[self.index(key)]
            self.load_data[self.index(key)] = df.loc[
                ~df['Gen_num'].astype(int).isin(pruned_nums)].reset_index(drop=True)
        print(f"prune_inactive_units: removed {len(pruned_nums)} of {len(gen)} units; "
              f"{len(gen) - len(pruned_nums)} remain")

    def set_storage_capex_override(self, value):
        """Set per-technology storage CAPEX overrides (YAML storage_capex_override).

        Replaces the ``Energy`` and/or ``Power`` row of the selected capex_es*.csv
        for the named technologies with a constant value in every year, inside
        capex_es_energy_par_adjust() / capex_es_pwr_par_adjust().  It therefore
        reaches every use of ``model.C_g_es_energy`` and ``model.C_g_es_pwr``:
        investment cost, the lifetime replacement cost and the ITC term.  FOM,
        VOM, RTE, duration, lifetime and all other data are unchanged.
        Used by the Experiment 1b storage cost sweeps (change (y): energy;
        change (z): optional power).

        Parameters
        ----------
        value : list of dict or None
            Each dict has ``tech`` (str, ``Tech`` in gen.csv / ``Tech_name`` in
            capex_es.csv) and at least one of ``energy`` (float, $/kWh) and
            ``power`` (float, $/kW), in the same units as the csv.  A key that is
            omitted leaves that row as in the csv.  None (or the YAML key omitted)
            disables overrides.

            Example (YAML)::

                storage_capex_override:
                  - tech: MDME_C2_Cand
                    energy: 25.0
                  - tech: SDHE_Cand
                    power: 300.0
                    energy: 150.0
        """
        if value:
            for item in value:
                keys = set(item)
                if 'tech' not in keys or not keys - {'tech'} or not keys <= {'tech', 'energy', 'power'}:
                    raise ValueError(f'storage_capex_override entry {item!r} must have key tech and '
                                     f'one or both of energy, power (no other keys)')
                for k in ('energy', 'power'):
                    if k in item and float(item[k]) < 0:
                        raise ValueError(f'storage_capex_override {k} must be >= 0: {item!r}')
            techs = [item['tech'] for item in value]
            if len(techs) != len(set(techs)):
                raise ValueError(f'storage_capex_override lists a tech more than once: {techs}')
        self.storage_capex_override = value or None

    def _apply_storage_capex_override(self, capex_es_df, cost):
        """Apply storage_capex_override to the Power or Energy rows of a capex_es frame.

        Parameters
        ----------
        capex_es_df : pandas.DataFrame
            capex_es*.csv rows already filtered to one ``Cost`` type (column dropped).
        cost : str
            ``'Power'`` (override key ``power``, $/kW) or ``'Energy'`` (key ``energy``, $/kWh).

        Returns
        -------
        capex_es_df : pandas.DataFrame
            Copy with the named techs set to a constant in every year column
            (unchanged object if there are no overrides for this cost type).
        """
        key = {'Power': 'power', 'Energy': 'energy'}[cost]
        unit = {'Power': '$/kW', 'Energy': '$/kWh'}[cost]
        items = [item for item in (self.storage_capex_override or []) if key in item]
        if not items:
            return capex_es_df
        capex_es_df = capex_es_df.copy()
        year_cols = [c for c in capex_es_df.columns if str(c).isdigit()]
        for item in items:
            rows = capex_es_df['Tech_name'] == item['tech']
            if not rows.any():
                raise ValueError(f"storage_capex_override: tech {item['tech']!r} not in capex_es ({cost} rows)")
            capex_es_df.loc[rows, year_cols] = float(item[key])
            print(f"storage_capex_override: {item['tech']} {key} CAPEX = {float(item[key])} {unit} (all years)")
        return capex_es_df

    def set_rte_override(self, value):
        """Set per-technology RTE overrides loaded from YAML rte_override key.

        Overrides are applied to ``model.rte_eff`` after the Param is initialized
        from ``storage.csv`` but before the model is solved.  Used by the E3
        RTE sweep experiment to vary REF_X_Cand efficiency across runs without
        creating separate data folders or modifying storage.csv.

        Parameters
        ----------
        value : list of dict or None
            Each dict must have the keys ``tech`` (str, matching the ``Tech``
            column in ``gen.csv``) and ``rte`` (float, 0 < rte <= 1).  Other
            keys, a value outside (0, 1] and a tech listed twice raise
            ValueError.  A tech that matches no unit raises ValueError later,
            in ExplanOptimizer (model.rte_eff patch).
            Pass ``None`` (or omit the ``rte_override`` YAML key entirely) to
            disable overrides and use storage.csv values as-is.

            Example (YAML)::

                rte_override:
                  - tech: REF_X_Cand
                    rte: 0.70
        """
        if value:
            for item in value:
                if not isinstance(item, dict) or set(item) != {'tech', 'rte'}:
                    raise ValueError(f'rte_override entry {item!r} must have exactly the keys tech and rte')
                if not 0.0 < float(item['rte']) <= 1.0:
                    raise ValueError(f'rte_override rte must satisfy 0 < rte <= 1: {item!r}')
            techs = [item['tech'] for item in value]
            if len(techs) != len(set(techs)):
                raise ValueError(f'rte_override lists a tech more than once: {techs}')
        self.rte_override = value or None

    # ********************Large Load Integration******************************
    def set_large_load_option(self,value):
        self.large_load_option = value

    def set_large_load_flex(self,value):
        self.large_load_flex = value

    def set_ll_self_sufficiency(self,value):
        self.ll_self_sufficiency = value

    def read_large_loads_config(self,cfg):
        loads = cfg.get("large_loads", [])
        self.large_load_option= cfg.get("large_load_option", False)
        self.large_load_flex = cfg.get("large_load_flex", False)
        self.ll_self_sufficiency = cfg.get("ll_self_sufficiency", 0.0)
        self.ll_curt_max_frac = cfg.get("ll_curt_max_frac", 0.25)
        # Derive flex flag: α=0 means no flexibility regardless of explicit flag
        if self.ll_curt_max_frac == 0.0:
            self.large_load_flex = False
        # Workload shifting (EC/ED scenarios)
        self.enable_workload_shifting = cfg.get("enable_workload_shifting", False)
        self.ws_gamma = float(cfg.get("ws_gamma", 0.10))
        self.processed_ll = []
        for l in loads:
            # validate required fields
            assert "id" in l and "bus" in l and "profile_file" in l and "deploy_year" in l and "capacity_mw" in l, \
                f"Large load configuration missing required fields. Required: id, bus, profile_file, deploy_year, capacity_mw. Got: {list(l.keys())}"
            current_dir = os.getcwd()
            pfile = os.path.join(current_dir, 'quest_planning','data_explan',cfg['data_folder'], 'large_loads', l['profile_file'])
            df = pd.read_csv(pfile)#, parse_dates=['datetime'])
            #df.set_index("datetime", inplace=True)
            # enforce 8760 or raise
            if len(df) != 8760:
                raise ValueError(f"profile {pfile} must have 8760 rows")
            # ensure normalized if declared
            if l.get("profile_type","normalized") == "normalized":
                if df['normalized'].max() <= 1.0 + 1e-6:
                    df['c_normalized'] = df['normalized']*l['capacity_mw']
                    l['profile_df'] = df
                else:
                    raise ValueError("profile_normalized appears >1.0")
            else:
                l['profile_df'] = df
            
            self.ll_load_growth = cfg.get(
                "large_load_growth",
                0.0
            )
            # ----------------------------
            # Onsite NG metadata
            # ----------------------------
            ng_cfg = l.get("onsite_resources", {}).get("ng", {})

            l["ng_candidate"] = ng_cfg.get(
                "candidate",
                False
            )

            l["ng_max_capacity_mw"] = ng_cfg.get(
                "max_capacity_mw",
                0
            )

            # ----------------------------
            # Onsite BESS metadata
            # ----------------------------
            bess_cfg = l.get("onsite_resources", {}).get("bess", {})

            l["bess_candidate"] = bess_cfg.get(
                "candidate",
                False
            )

            l["bess_max_power_mw"] = bess_cfg.get(
                "max_power_mw",
                0
            )

            l["bess_max_energy_mwh"] = bess_cfg.get(
                "max_energy_mwh",
                0
            )
                        
            self.processed_ll.append(l)
            self.large_load_buses = [
                l['bus']
                for l in self.processed_ll
            ]           

        return self.processed_ll
    
    def construct_load_blocks_ll(self,ll):
        if self.block_selection.lower() == 'repr_weeks_chrono_linked':
            raise NotImplementedError('Repr_Weeks_Chrono_Linked is not implemented for large loads (large_load_option).')
        #for ll in self.processed_ll:
        load_df = ll['profile_df']
        #print(load_df)
        # Assume ll_profile has a 'datetime' column and a load column (e.g., 'normalized' or MW)
        
        load_df["datetime"] = pd.to_datetime(
            load_df["datetime"], format='mixed')#, infer_datetime_format=True
        load_df["day"] = pd.to_datetime(
            load_df["day"], format='mixed').dt.date#, infer_datetime_format=True
        load_df["hour"] = pd.to_datetime(
            load_df["datetime"], format='mixed').dt.hour#, infer_datetime_format=True

        load_df['month'] = pd.DatetimeIndex(
            load_df["datetime"]).month
        

        years = np.unique(load_df['year'].values)
        
        if self.block_selection.lower() == 'Seasonal_blocks'.lower():
            '''
            Develop seasonal blocks..
            
            for each season --> partition into 
                12AM-6AM
                6AM-10AM
                10AM-2PM
                2PM-6PM
                6PM-12AM
            then add one peak block...
                12AM-6AM
                6AM-10AM
                10AM-2PM
                2PM-6PM
                6PM-12AM 
            TOTAL: 25 operating conditions/year
            
            '''
            sim_block = pd.DataFrame()
            dt_info = pd.DataFrame()
            
            load_df1 = load_df.set_index(
                'datetime') 
            load_df_y = load_df1
            seasons = [1, 1, 2, 2, 2,
                        3, 3, 3, 4, 4, 4, 1]
            month_to_season = dict(
                zip(range(1, 13), seasons))
        
            load_df_y['s'] = load_df_y['month'].map(
                month_to_season)
            
            hours_b = [0,0,0,0,0,0,0,1,1,1,1,2,2,2,2,3,3,3,3,4,4,4,4,4]
            hour_to_block = dict(
                zip(range(0,24), hours_b))
            load_df_y['block'] = load_df_y['hour'].map(
                hour_to_block)

            load_df_y['day_of_week'] = load_df_y['day'].apply(
                date.isoweekday)

            load_df_y_pivotc = load_df_y.pivot_table(index=['s','block'], values=[
                'c_normalized'], aggfunc='count').to_dict()
            peak_block = {(5,0):7,(5,1):4,(5,2):4,(5,3):4,(5,4):4}
            s_i_weight = load_df_y_pivotc['c_normalized'] | peak_block
            
            load_df_y_pivot = load_df_y.pivot_table(index=['block', 's'], values=[
                'c_normalized'], aggfunc='mean') #'day_of_week', np.mean
            
            #now add peak conditions
            # find peak summer week
            load_df_y_summer = load_df_y.loc[load_df_y['s'] == 3]
            # find peak value
            peak_day_hr = load_df_y_summer.loc[load_df_y_summer['c_normalized']
                                                == np.max(load_df_y_summer['c_normalized'])].index
            # select the day
            peak_day = load_df_y_summer.loc[load_df_y_summer['c_normalized'] ==
                                            np.max(load_df_y_summer['c_normalized'])]['day'].values[0]
            #find hourly profile
            peak_week_profile = pd.concat(
                [load_df_y_summer.loc[load_df_y_summer['day'] == peak_day]])
            peak_week_profile_pivot = peak_week_profile.pivot_table(index=['block', 's'], values=[
                'c_normalized'], aggfunc='mean')
            # put together peak block + season blocks
            for y in self.years:  
                if y == self.years[0]:
                    load_df_y_pivot = load_df_y_pivot.reset_index()
                    sim_block[str(y)] = pd.concat([load_df_y_pivot.loc[load_df_y_pivot['s'] == 1]['c_normalized'],
                                                    load_df_y_pivot.loc[load_df_y_pivot['s']
                                                                        == 2]['c_normalized'],
                                                    load_df_y_pivot.loc[load_df_y_pivot['s']
                                                                        == 3]['c_normalized'],
                                                    load_df_y_pivot.loc[load_df_y_pivot['s']
                                                                        == 4]['c_normalized'],
                                                    peak_week_profile_pivot['c_normalized']], ignore_index=True)
                else:
                    idx = np.where(
                        np.array(self.years) == y)[0][0]
                    prev_y = self.years[idx-1]

                    years_since_base = y - self.years[0]#self.year_gap_array[self.years.index(y)]
                    sim_block[str(y)] = (1 + self.ll_load_growth) ** years_since_base * sim_block[str(self.years[0])]

                    #sim_block[str(y)] = (
                        #1+(self.year_gap_array[self.years.index(y)]*self.load_growth))*sim_block[str(prev_y)]

            hour_duration = [
                13.0357, 13.0357, 12.0357, 13.0357, 1]#Check validity
            season_time_duration = s_i_weight
            #time_duration = [7,4,4,4,4,7,4,4,4,4,7,4,4,4,4,7,4,4,4,4,7,4,4,4,4]
            season_num = 5
            dt_info = None
        
        
        elif self.block_selection.lower() == 'Repr_Weeks'.lower():

            sim_block = pd.DataFrame()
            dt_info = pd.DataFrame()

            load_df1 = load_df.set_index(
                'datetime') 
            load_df_y = load_df1

            seasons = [1, 1, 2, 2, 2,
                        3, 3, 3, 4, 4, 4, 1]
            month_to_season = dict(
                zip(range(1, 13), seasons))

            load_df_y['s'] = load_df_y['month'].map(
                month_to_season)

            load_df_y['day_of_week'] = load_df_y['day'].apply(
                date.isoweekday)

            load_df_y_pivot = load_df_y.pivot_table(index=['day_of_week', 'hour', 's'], values=[
                'c_normalized'], aggfunc='mean')
            # find peak summer week
            load_df_y_summer = load_df_y.loc[load_df_y['s'] == 3]

            # find peak value - unused
            peak_day_hr = load_df_y_summer.loc[load_df_y_summer['c_normalized']
                                                == np.max(load_df_y_summer['c_normalized'])].index

            # select the day
            peak_day = load_df_y_summer.loc[load_df_y_summer['c_normalized'] ==
                                            np.max(load_df_y_summer['c_normalized'])]['day'].values[0]

            # find week number
            week_of_num = peak_day.isocalendar()

            weekday = peak_day.isoweekday()

            start_of_week = peak_day - \
                datetime.timedelta(days=weekday)

            week_dates = [start_of_week +
                            datetime.timedelta(days=d) for d in range(7)]
            peak_week_profile = pd.concat(
                [load_df_y_summer.loc[load_df_y_summer['day'] == week_dates[i]] for i in range(np.size(week_dates))])

            # put together peak week + average weeks
            self.set_years_hours(self.years)
            for y in self.years: 
                if y == self.years[0]:
                    load_df_y_pivot = load_df_y_pivot.reset_index()
                    sim_block[str(y)] = pd.concat([load_df_y_pivot.loc[load_df_y_pivot['s'] == 1]['c_normalized'],
                                                    load_df_y_pivot.loc[load_df_y_pivot['s']
                                                                        == 2]['c_normalized'],
                                                    load_df_y_pivot.loc[load_df_y_pivot['s']
                                                                        == 3]['c_normalized'],
                                                    load_df_y_pivot.loc[load_df_y_pivot['s']
                                                                        == 4]['c_normalized'],
                                                    peak_week_profile['c_normalized']], ignore_index=True)
                else:
                    idx = np.where(
                        np.array(self.years) == y)[0][0]
                    prev_y = self.years[idx-1]
                    
                    years_since_base = y - self.years[0]#self.year_gap_array[self.years.index(y)]
                    sim_block[str(y)] = (1 + self.ll_load_growth) ** years_since_base * sim_block[str(self.years[0])]

                    #sim_block[str(y)] = (
                        #  1+(self.year_gap_array[self.years.index(y)]*self.load_growth))*sim_block[str(prev_y)]#self.load_growth/100))*sim_block[str(prev_y)]

            hour_duration = [
                13.0357, 13.0357, 12.0357, 13.0357, 1]
            
            
            season_num = 5
            
            s_i_weight = {}
            for s in range(season_num+1):
                for i in range(168+1):
                    if s==1 or s==2 or s==4:
                        s_i_weight[s,i] = 13.0357
                    elif s==3:
                        s_i_weight[s,i] = 12.0357
                    elif s==5:
                        s_i_weight[s,i] = 1
            
            season_time_duration = s_i_weight
            dt_info = None
            
        elif self.block_selection.lower() == 'Repr_3Days_Season'.lower():
            sim_block = pd.DataFrame()
            dt_info = pd.DataFrame()

            # map months to seasons
            seasons = [1, 1, 2, 2, 2, 3, 3, 3, 4, 4, 4, 1]
            month_to_season = dict(zip(range(1, 13), seasons))
            load_df['s'] = load_df['month'].map(month_to_season)

            # --- build base year block ---
            base_year = self.years[0]
            load_df_base = load_df.copy() #load_df.loc[load_df['year'] == base_year].copy()
            all_season_load = []
            all_season_dtime = []

            for s in sorted(np.unique(seasons)):
                load_df_s = load_df_base.loc[load_df_base['s'] == s]
                #print(load_df_s)
                # build daily matrix (rows = days, cols = 24h)
                daily = []
                day_keys = []
                for day, g in load_df_s.groupby('day'):
                    
                    if len(g) == 24:
                        daily.append(g.sort_values('datetime')['c_normalized'].values)
                        day_keys.append(day)
                daily = np.array(daily)

                reps = []
                print(f'Season {s}, found {daily.shape[0]} full days for base year {base_year}')
                if daily.shape[0] >= 3:
                    print(f'Using KMeans to find representative days for season {s}')
                    try:
                        km = KMeans(n_clusters=3, random_state=0).fit(daily)
                        centers = km.cluster_centers_
                        for c in range(3):
                            idx = int(np.argmin(np.linalg.norm(daily - centers[c], axis=1)))
                            reps.append(day_keys[idx])
                    except Exception as e:
                        logging.warning(f"KMeans failed for season {s} (fallback): {e}")
                        # fall through to quantile/fallback logic below

                # If we didn't get 3 reps from kmeans (or never ran it), use peak-based fallback.
                if len(reps) < 3:
                    if len(day_keys) > 0:
                        # daily might be empty or small; compute peaks where possible
                        daily_peaks = pd.Series({day_keys[i]: daily[i].max() for i in range(len(day_keys))})
                        top = daily_peaks.sort_values(ascending=False).index.tolist()

                        if len(top) == 0:
                            # no full days with 24h values — fall back to any available day_keys (even if partial)
                            reps = (day_keys * 3)[:3]
                        else:
                            # repeat top entries to ensure length 3, but avoid an infinite loop
                            reps = (top * 3)[:3]
                    else:
                        # No days at all for this season — skip season (or choose a more aggressive fallback)
                        logging.warning(f"No candidate days found for season {s} (year {y}); skipping this season")
                        continue  # skip to next season

                # Final safety: ensure exactly 3 reps
                if len(reps) > 3:
                    reps = reps[:3]
                elif len(reps) < 3:
                    reps = (reps * 3)[:3]

                for d in reps:
                    d_profile = load_df_s.loc[load_df_s['day'] == d].sort_values('datetime').iloc[:24]
                    all_season_load.extend(d_profile['c_normalized'].values)
                    all_season_dtime.extend(d_profile['datetime'].values)

            # add annual peak day
            peak_day = load_df_base.loc[load_df_base['c_normalized'] ==
                                        np.max(load_df_base['c_normalized'])]['day'].values[0]
            peak_profile = load_df_base.loc[load_df_base['day'] == peak_day].sort_values('datetime').iloc[:24]
            all_season_load.extend(peak_profile['c_normalized'].values)
            all_season_dtime.extend(peak_profile['datetime'].values)

            # store base year block
            sim_block[str(base_year)] = all_season_load
            dt_info[str(base_year)] = all_season_dtime
            season_num = 5
            hour_duration = [30.431, 30.431, 28.107, 30.431, 2.333]
            #(7/3)*[
                #13.0357, 13.0357, 12.0357, 13.0357, 1]

            # --- scale for future years using load growth ---
            for y in self.years[1:]:
                years_since_base = self.year_gap_array[self.years.index(y)]
                growth_factor = (1 + self.ll_load_growth) ** years_since_base
                sim_block[str(y)] = growth_factor * sim_block[str(base_year)]
                # keep same dt_info
                dt_info[str(y)] = all_season_dtime
            
            s_i_weight = {}
            for s in range(season_num+1):
                for i in range(72+1):
                    if s==1 or s==2 or s==4:
                        s_i_weight[s,i] = 30.431
                    elif s==3:
                        s_i_weight[s,i] = 30.431
                    elif s==5:
                        s_i_weight[s,i] = 1
            
            season_time_duration = s_i_weight

        elif self.block_selection.lower() == 'Repr_3Days_Season_Linked'.lower():
            # Identical load-block construction to Repr_3Days_Season.
            # The only difference is in the SOC constraints (explan_constraints.py):
            # for LDES storage the SOC at the start of each season s>1 is set to
            # the SOC at the end of season s-1 (cross-season linking) rather than
            # resetting to ini_level.  Non-LDES storage is unchanged (daily reset).
            sim_block = pd.DataFrame()
            dt_info = pd.DataFrame()

            seasons = [1, 1, 2, 2, 2, 3, 3, 3, 4, 4, 4, 1]
            month_to_season = dict(zip(range(1, 13), seasons))
            load_df['s'] = load_df['month'].map(month_to_season)

            base_year = self.years[0]
            load_df_base = load_df.copy()
            all_season_load = []
            all_season_dtime = []

            for s in sorted(np.unique(seasons)):
                load_df_s = load_df_base.loc[load_df_base['s'] == s]
                daily = []
                day_keys = []
                for day, g in load_df_s.groupby('day'):
                    if len(g) == 24:
                        daily.append(g.sort_values('datetime')['c_normalized'].values)
                        day_keys.append(day)
                daily = np.array(daily)

                reps = []
                print(f'Season {s}, found {daily.shape[0]} full days for base year {base_year}')
                if daily.shape[0] >= 3:
                    print(f'Using KMeans to find representative days for season {s}')
                    try:
                        km = KMeans(n_clusters=3, random_state=0).fit(daily)
                        centers = km.cluster_centers_
                        for c in range(3):
                            idx = int(np.argmin(np.linalg.norm(daily - centers[c], axis=1)))
                            reps.append(day_keys[idx])
                    except Exception as e:
                        logging.warning(f"KMeans failed for season {s} (fallback): {e}")

                if len(reps) < 3:
                    if len(day_keys) > 0:
                        daily_peaks = pd.Series({day_keys[i]: daily[i].max() for i in range(len(day_keys))})
                        top = daily_peaks.sort_values(ascending=False).index.tolist()
                        reps = (top * 3)[:3] if top else (day_keys * 3)[:3]
                    else:
                        logging.warning(f"No candidate days for season {s}; skipping")
                        continue

                if len(reps) > 3:
                    reps = reps[:3]
                elif len(reps) < 3:
                    reps = (reps * 3)[:3]

                for d in reps:
                    d_profile = load_df_s.loc[load_df_s['day'] == d].sort_values('datetime').iloc[:24]
                    all_season_load.extend(d_profile['c_normalized'].values)
                    all_season_dtime.extend(d_profile['datetime'].values)

            peak_day = load_df_base.loc[load_df_base['c_normalized'] ==
                                        np.max(load_df_base['c_normalized'])]['day'].values[0]
            peak_profile = load_df_base.loc[load_df_base['day'] == peak_day].sort_values('datetime').iloc[:24]
            all_season_load.extend(peak_profile['c_normalized'].values)
            all_season_dtime.extend(peak_profile['datetime'].values)

            sim_block[str(base_year)] = all_season_load
            dt_info[str(base_year)] = all_season_dtime
            season_num = 5
            hour_duration = [30.431, 30.431, 28.107, 30.431, 2.333]

            for y in self.years[1:]:
                years_since_base = self.year_gap_array[self.years.index(y)]
                growth_factor = (1 + self.ll_load_growth) ** years_since_base
                sim_block[str(y)] = growth_factor * sim_block[str(base_year)]
                dt_info[str(y)] = all_season_dtime

            s_i_weight = {}
            for s in range(season_num + 1):
                for i in range(72 + 1):
                    if s in (1, 2, 3, 4):
                        s_i_weight[s, i] = 30.431
                    elif s == 5:
                        s_i_weight[s, i] = 1

            season_time_duration = s_i_weight

        elif self.block_selection.lower() == 'Full_Year'.lower():
            # CJN fixed temporarily - 7/3
            if len(self.years) == 1:
                sim_block = pd.DataFrame()
                dt_info = pd.DataFrame()
                seasons = [1, 1, 2, 2, 2,
                            3, 3, 3, 4, 4, 4, 1]
                month_to_season = dict(
                    zip(range(1, 13), seasons))
                load_df['s'] = load_df['month'].map(
                    month_to_season)
                #for y in self.years:
                    # load for year y
                    #load_df_y = load_df.loc[load_df['year'] == y]

                sim_block[str(
                    self.years[0])] = load_df['c_normalized'].values
                dt_info[str(
                    self.years[0])] = load_df['datetime'].values
                
                season_time_duration = 1 

            else:
                raise Exception(
                    "Can only select one simulation year if 8760 time steps are chosen")

            hour_duration = [1.0, 1, 1, 1]
            season_num = 4
        else:
            raise Exception(
                    "Invalid selection")
              

        self.load_blocks_ll[ll['id']] = sim_block
        #self.dt_info = dt_info
        #self.create_season_map()
        #self.S = season_num
        #self.hour_duration = hour_duration
        #self.season_time_duration = season_time_duration

    def load_par_adjust_ll(self,ll):
        """

        Adjust the load parameter for large loads to be inputted into the pyomo models

        Parameters
        ----------
        df : input dataframe
        bus_frac : array of percenatages to distribute load
        block_selection: specify block selection

        Returns
        -------
        load_dict_ll : dictionary containing input ready data

        """
        df = self.load_blocks_ll[ll['id']]
        bus_frac = list(
            self.load_data[self.index('bus')]['Load_share'].values)       
        years = self.years   
        df.columns = self.years
        time, year = np.shape(df)
        bus_num = ll['bus']
        
        
        if self.block_selection.lower() == 'Peak_day'.lower():
            time, year = np.shape(df)
            time_array = np.array(np.arange(0, 24))
            season_array = 1
            df1 = pd.DataFrame(data=df.unstack(level=0))

            df1['s'] = season_array
            df1 = df1.reset_index()
            df1.columns = ['y', 'i', 'total', 's']
            df1['i'] = np.concatenate([time_array]*year)
        if self.block_selection.lower() == 'Peak_Week_Season'.lower():
            # for Peak week only
            time, year = np.shape(df)
            time_array = np.concatenate(
                [np.array(np.arange(0, 168))]*4)
            season_array = self.season_map(
                self.dt_info).unstack(level=0)[years]
            season_array = season_array.values
            df1 = pd.DataFrame(data=df.unstack(level=0))

            df1['s'] = season_array
            df1 = df1.reset_index()
            df1.columns = ['y', 'i', 'total', 's']
            df1['i'] = time_array
        if self.block_selection.lower() == 'Seasonal_blocks'.lower():
            time, year = np.shape(df)
            time_array = np.concatenate(
                [np.array(np.arange(0, 5))]*5)
            season_array = np.concatenate([np.ones(
                5)*1, np.ones(5)*2, np.ones(5)*3, np.ones(5)*4, np.ones(5)*5])
            df1 = pd.DataFrame(data=df.unstack(level=0))

            df1['i'] = np.concatenate([time_array]*year)
            df1['s'] = np.concatenate([season_array]*year)

            df1 = df1.reset_index()
            df1.columns = ['y', 'drop', 'total', 'i', 's']
            df1 = df1.drop('drop', axis=1)
        if self.block_selection.lower() == 'Repr_weeks'.lower():
            # Derive time_array/season_array from actual df1 shape to handle
            # variable-length peak weeks (peak week may have <168 hours when
            # the selected week crosses a month/season boundary in the data).
            # Hardcoding 168*5=840 caused a ValueError length mismatch when the
            # actual block has 816 rows (162*4 avg seasons + 168 peak season).
            time, year = np.shape(df)
            df1 = pd.DataFrame(data=df.unstack(level=0))
            rows_per_year = len(df1) // year
            # 5 seasons: 4 average weeks + 1 peak week (always a full 7-day week)
            peak_hrs = 168
            hrs_per_avg_season = (rows_per_year - peak_hrs) // 4
            time_array = np.concatenate(
                [np.arange(0, hrs_per_avg_season)] * 4 +
                [np.arange(0, peak_hrs)]
            )
            season_array = np.concatenate(
                [np.ones(hrs_per_avg_season) * s for s in range(1, 5)] +
                [np.ones(peak_hrs) * 5]
            )

            df1['i'] = np.concatenate([time_array] * year)
            df1['s'] = np.concatenate([season_array] * year)

            df1 = df1.reset_index()
            df1.columns = ['y', 'drop', 'total', 'i', 's']
            df1 = df1.drop('drop', axis=1)
        if self.block_selection.lower() in ('repr_3days_season', 'repr_3days_season_linked'):
            time, year = np.shape(df)
            # indices inside a year: 72 hours per season * 4 + 24 peak = 312
            time_array = np.concatenate([
                np.arange(0, 3 * 24),
                np.arange(0, 3 * 24),
                np.arange(0, 3 * 24),
                np.arange(0, 3 * 24),
                np.arange(0, 24)
            ])
            season_array = np.concatenate([
                np.ones(3 * 24) * 1,
                np.ones(3 * 24) * 2,
                np.ones(3 * 24) * 3,
                np.ones(3 * 24) * 4,
                np.ones(24) * 5
            ])
            df1 = pd.DataFrame(data=df.unstack(level=0))
            df1['i'] = np.concatenate([time_array] * year)
            df1['s'] = np.concatenate([season_array] * year)
            df1 = df1.reset_index()
            df1.columns = ['y', 'drop', 'total', 'i', 's']
            df1 = df1.drop('drop', axis=1)

        if self.block_selection.lower() == 'Full_year'.lower() or self.block_selection.lower() == 'Full_year_MY'.lower():
            time, year = np.shape(df)
            time_array = np.array(np.arange(0, time))
            # .unstack(level=0)
            season_array = self.season_map
            df1 = pd.DataFrame(data=df.unstack(level=0))

            df1['i'] = np.concatenate([time_array]*year)
            
            if self.block_selection.lower() == 'Full_Year_MY'.lower():
                df1['s'] = np.concatenate(
                    [season_array[season_array.columns[0]]]*year)
            else:
                df1['s'] = np.concatenate(
                    [season_array]*year)
            df1 = df1.reset_index()
            df1.columns = ['y', 'drop', 'total', 'i', 's']
            df1 = df1.drop('drop', axis=1)

            # Find season start hour and end hour for ES constraints
            if self.block_selection.lower() == 'Full_Year_MY'.lower():
                season_time_array = pd.DataFrame(
                    [season_array[season_array.columns[0]].values, time_array], index=['s', 'i']).T
            else:
                season_time_array = pd.DataFrame(
                    [season_array.values, time_array], index=['s', 'i']).T
            
            # Find the first and last hour of each season
            season_time_array['s'] = season_time_array['s'].astype(int)
            season_time_array['i'] = season_time_array['i'].astype(int)
            
            season_changes = season_time_array['s'].ne(season_time_array['s'].shift())
            season_starts = season_time_array.index[season_changes].tolist()
            season_ends = (season_time_array.index[season_changes.shift(-1, fill_value=False)]).tolist()
            #if season_ends[-1] != season_time_array.index[-1]:
                #season_ends.append(season_time_array.index[-1])

            self.start_hr = season_starts
            self.end_hr = season_ends

            #find last hour of one season and first hour of next
            
            #fh = np.array(season_time_array.index[season_changes])  # first hour of each season neglect t=0
            fh = np.array(season_time_array.index[season_changes])[1:]  # first hour of each season, skip the first
            lh = np.array(season_time_array.index[season_changes.shift(-1, fill_value=False)])  # last hour of each season

            self.last_hr = lh
            self.first_hr = fh

            '''
            lh = []#last hour
            fh = []#first hour
            for i in np.unique(season_time_array['i']):
                
                if i != 0:
                    s = season_time_array['s'][i]
                    s_1 = season_time_array['s'][i-1]
                    if s != s_1:  # and i != 0:
                        lh = np.concatenate(
                            (lh, i-1), axis=None)
                        fh = np.concatenate(
                            (fh, i), axis=None)
            '''
            
                        
            

        
        
        #for b in np.arange(0, len(bus_nums)):
        # Apply deployment year
        deploy_year = ll['deploy_year']
        df1.loc[df1['y'] < deploy_year, 'total'] = 0

        # Assign load to bus
        df1[bus_num] = df1['total']

        # Build multi-index
        df1 = df1.set_index(['y', 's', 'i'])

        # Remove temporary column
        df1 = df1.drop(columns=['total'])

        df_final = pd.DataFrame(df1.stack())
        df_final = df_final.rename_axis(
            ['y', 's', 'i', 'b'],
            axis=0
        )

        df_final = df_final.reset_index()
        df_final = df_final.set_index(
            ['b', 'y', 's', 'i']
        )

        ll_bus_load = df_final.to_dict()[0]

        return ll_bus_load


    def process_large_loads(self):
        '''Process large loads if applicable'''
        if self.large_load_option == True:
            self.load_blocks_ll = {}
            self.load_dict_ll = {}
            for ll in self.processed_ll:
                self.construct_load_blocks_ll(ll)
                
                self.load_dict_ll.update(
                    self.load_par_adjust_ll(ll)
                )
            #print("\nMerged LL Dict")

            #for k,v in list(self.load_dict_ll.items())[:20]:
            #    print(k,v)

            #print("Total Entries:", len(self.load_dict_ll))
            #print("Max LL:", max(self.load_dict_ll.values()))
        else:
            self.load_blocks_ll = None
            self.load_dict_ll = None
    '''************************************************************************'''

    def get_data(self):
        """
        Load all data from csv files for input into the model.
        """
        print("Import data from Excel")
        #Load csv data
        # Optional existing-hydro profile (hydro.csv).  Loaded only when the file
        # exists so datasets without it are unaffected.  Appended/removed in place
        # (always the last entry) so data_ls.index references held elsewhere stay valid.
        self.has_hydro_profile = os.path.exists(os.path.join(self.data_dir, 'hydro.csv'))
        if not isinstance(self.data_ls, list):
            self.data_ls = list(self.data_ls)
            self.index = self.data_ls.index
        if self.has_hydro_profile and 'hydro' not in self.data_ls:
            self.data_ls.append('hydro')
        elif not self.has_hydro_profile and 'hydro' in self.data_ls:
            self.data_ls.remove('hydro')
        self.load_data = {self.index(key): pd.read_csv(self.data_dir + f"/{key}.csv") for key in self.data_ls}
        # Optional YAML retirement_year_override (per-technology RetYr)
        self._apply_retirement_year_override()
        # Optional YAML prune_inactive_units (drop units fixed at zero capacity)
        self._prune_inactive_units()

        #Set scalars and index
        self.scalars = self.load_data[self.index('scalars')].set_index('Scalar')
        # Get tech_nums and bus nums
        self.get_tech_nums()
        self.define_bus_nums()

    def get_tech_nums(self):
        
        '''
        Develop generator tech number sets - Improved process flow
        TODO: move to csv files for improved usability
        '''
        #define gen dataframe
        df = self.load_data[self.index('gen')]

        # Define technology categories
        self.tech_categories = {
            'thermal': ['Nuclear', 'Coal', 'Gas', 'Gas_CT', 'Gas_CC', 'Geothermal', 'Oil_CT', 'Oil_ST', 'Hydro', 'Gas_Cand', 'Gas_CC_Cand','Gas_CT_Cand', 'SMR_Cand', 'Gas_LL_Cand'],
            'nuclear': ['Nuclear','SMR_Cand'],
            'coal' : ['Coal'],
            'oil' : ['Oil_CT','Oil_St'],
            'retire': ['Coal', 'Gas', 'Gas_CT', 'Gas_CC', 'Oil_CT', 'Oil_ST'],
            'upv_ex': ['Solar', 'Solar_PPA', 'Solar_RT', 'CSP'],
            'wind_ex': ['Wind', 'Wind_PPA'],
            'upv_can': ['Solar_Cand','Solar_LL_Cand'],
            'wind_can': ['Wind_Cand','Wind_LL_Cand'],
            'ng': ['Gas', 'Gas_CC', 'Gas_CT', 'Gas_Cand', 'Gas_CC_Cand','Gas_CT_Cand', 'Gas_LL_Cand'],
            'storage': ['ES', 'ES_PPA', 'ES_4hr_Cand', 'ES_6hr_Cand', 'ES_8hr_Cand', 'ES_10hr_Cand', 'ES_100hr_Cand', 'Li_Ion_Cand', 'Li_Ion_Cand_1', 'Li_Ion_Cand_2', 'Li_Ion_Cand_3', 'Li_Ion_Cand_4', 'Li_Ion_Cand_5', 'Li_Ion_Cand_6', 'Li_Ion_Cand_7', 'Li_Ion_Cand_8', 'Li_Ion_Cand_9', 'Li_Ion_Cand_10', 'Flow_Cand', 'Grav_Cand', 'PSH_Cand', 'Therm_Cand', 'CAES_Cand', 'Hydrogen_Cand', 'Zinc_Cand', 'Iron_Air_Cand', 'Li_Ion_Cand_LL_Cand', 'SDE_H_Cand', 'MDF_M_Cand', 'MDF_E_Cand', 'LDT_L_Cand', 'LDT_M_Cand', 'LDM_H_Cand', 'LDM_L_Cand', 'ULC_Cand', 'REF_X_Cand', 'SDHE_Cand', 'MDME_C1_Cand', 'MDME_C2_Cand', 'MDME_C3_Cand', 'MDME_C4_Cand', 'MDME_C5_Cand', 'LDLE_C1_Cand', 'LDLE_C2_Cand', 'LDLE_C3_Cand', 'LDLE_C4_Cand', 'LDLE_C5_Cand'],
            'storage_cand': ['ES_4hr_Cand', 'ES_6hr_Cand', 'ES_8hr_Cand', 'ES_10hr_Cand', 'ES_100hr_Cand', 'Li_Ion_Cand', 'Li_Ion_Cand_1', 'Li_Ion_Cand_2', 'Li_Ion_Cand_3', 'Li_Ion_Cand_4', 'Li_Ion_Cand_5', 'Li_Ion_Cand_6', 'Li_Ion_Cand_7', 'Li_Ion_Cand_8', 'Li_Ion_Cand_9', 'Li_Ion_Cand_10', 'Flow_Cand', 'Grav_Cand', 'PSH_Cand', 'Therm_Cand', 'CAES_Cand', 'Hydrogen_Cand', 'Zinc_Cand', 'Iron_Air_Cand', 'Li_Ion_Cand_LL_Cand', 'SDE_H_Cand', 'MDF_M_Cand', 'MDF_E_Cand', 'LDT_L_Cand', 'LDT_M_Cand', 'LDM_H_Cand', 'LDM_L_Cand', 'ULC_Cand', 'REF_X_Cand', 'SDHE_Cand', 'MDME_C1_Cand', 'MDME_C2_Cand', 'MDME_C3_Cand', 'MDME_C4_Cand', 'MDME_C5_Cand', 'LDLE_C1_Cand', 'LDLE_C2_Cand', 'LDLE_C3_Cand', 'LDLE_C4_Cand', 'LDLE_C5_Cand'],
            #'storage_cand_year': ['Li_Ion_Cand_2', 'Li_Ion_Cand_3', 'Li_Ion_Cand_4', 'Li_Ion_Cand_5', 'Li_Ion_Cand_6', 'Li_Ion_Cand_7', 'Li_Ion_Cand_8', 'Li_Ion_Cand_9', 'Li_Ion_Cand_10'],
            'ldes': ['ES_100hr_Cand', 'Grav_Cand', 'PSH_Cand', 'Therm_Cand', 'CAES_Cand', 'Hydrogen_Cand', 'Zinc_Cand', 'Flow_Cand', 'Iron_Air_Cand', 'MDF_M_Cand', 'MDF_E_Cand', 'LDT_L_Cand', 'LDT_M_Cand', 'LDM_H_Cand', 'LDM_L_Cand', 'ULC_Cand', 'REF_X_Cand', 'MDME_C1_Cand', 'MDME_C2_Cand', 'MDME_C3_Cand', 'MDME_C4_Cand', 'MDME_C5_Cand', 'LDLE_C1_Cand', 'LDLE_C2_Cand', 'LDLE_C3_Cand', 'LDLE_C4_Cand', 'LDLE_C5_Cand'],
            'dr': ['DR_Cand'],
            'renewables': ['Solar', 'Solar_RT', 'CSP', 'Solar_PPA', 'Hydro', 'Wind', 'Wind_PPA', 'Solar_Cand', 'Wind_Cand','Solar_LL_Cand','Wind_LL_Cand'],
            'candidates': ['Solar_Cand', 'Wind_Cand', 'Gas_Cand', 'Gas_CC_Cand','Gas_CT_Cand', 'ES_4hr_Cand', 'ES_6hr_Cand', 'ES_8hr_Cand', 'ES_10hr_Cand', 'ES_100hr_Cand', 'Li_Ion_Cand', 'Li_Ion_Cand_1', 'Li_Ion_Cand_2', 'Li_Ion_Cand_3', 'Li_Ion_Cand_4', 'Li_Ion_Cand_5', 'Li_Ion_Cand_6', 'Li_Ion_Cand_7', 'Li_Ion_Cand_8', 'Li_Ion_Cand_9', 'Li_Ion_Cand_10', 'Flow_Cand', 'Grav_Cand', 'PSH_Cand', 'Therm_Cand', 'CAES_Cand', 'Hydrogen_Cand', 'Zinc_Cand', 'DR_Cand', 'Iron_Air_Cand','Gas_LL_Cand','Li_Ion_Cand_LL_Cand','Solar_LL_Cand','Wind_LL_Cand', 'SDE_H_Cand', 'MDF_M_Cand', 'MDF_E_Cand', 'LDT_L_Cand', 'LDT_M_Cand', 'LDM_H_Cand', 'LDM_L_Cand', 'ULC_Cand', 'REF_X_Cand', 'SDHE_Cand', 'MDME_C1_Cand', 'MDME_C2_Cand', 'MDME_C3_Cand', 'MDME_C4_Cand', 'MDME_C5_Cand', 'LDLE_C1_Cand', 'LDLE_C2_Cand', 'LDLE_C3_Cand', 'LDLE_C4_Cand', 'LDLE_C5_Cand'],
            'exist': ['Nuclear', 'Coal', 'Gas', 'Gas_CT', 'Gas_CC', 'Geothermal', 'Oil_CT', 'Oil_ST', 'Hydro', 'Wind_PPA', 'Wind', 'Solar_PPA', 'ES_PPA', 'Solar', 'Solar_RT', 'CSP', 'ES'],
            'large_load_gen': ['Solar_LL_Cand','Wind_LL_Cand','Gas_LL_Cand','Li_Ion_Cand_LL_Cand'],
            'large_load_sto': ['Li_Ion_Cand_LL_Cand'],
            'large_load_ng':  ['Gas_LL_Cand'],
        }

        # Existing hydro: profile-driven run-of-river dispatch (cHydroExist) when
        # hydro.csv is present; otherwise legacy behaviour (Hydro in 'thermal',
        # bounded only by nameplate, no energy limit).
        if getattr(self, 'has_hydro_profile', False):
            self.tech_categories['thermal'] = [
                t for t in self.tech_categories['thermal'] if t != 'Hydro']
            self.tech_categories['hydro_ex'] = ['Hydro']
        else:
            self.tech_categories['hydro_ex'] = []
            if (df['Tech'] == 'Hydro').any():
                logging.warning('No hydro.csv in dataset: existing Hydro is modelled as '
                                'thermal (nameplate-bounded, no energy limit).')

        # Initialize dictionary to hold generator numbers
        tech_nums = {}

        # Populate the dictionary with generator numbers for each technology category
        for category, techs in self.tech_categories.items():
            tech_nums[category] = df.loc[df['Tech'].isin(techs), 'Gen_num'].values

        self.tech_nums = tech_nums
        
    def round_params(self,data_dict):
        '''
        Optional function to round parameter values
        '''
        for k, v in data_dict.items():
            data_dict[k] = round(v, 2)
        #data_df = data_df[0].apply(lambda x: 0 if x < 0.01 else x)
        return data_dict
         
    def define_bus_nums(self):
        '''
        Define bus numbers to be used in model to define sets
        '''
        gen_df = self.load_data[self.index('gen')]
        branch_df = self.load_data[self.index('branch')]

        # Define a helper function to extract bus numbers based on generator numbers
        def get_bus_nums(tech_key):
            return gen_df.loc[gen_df['Gen_num'].isin(self.tech_nums[tech_key]), 'Bus_num'].values

        # Utilize the helper function for each technology category
        self.bus_sto_num = get_bus_nums('storage')
        self.bus_therm_num = get_bus_nums('thermal')
        self.bus_ren_num = get_bus_nums('renewables')
        self.bus_cand_num = get_bus_nums('candidates')
        self.bus_exist_num = get_bus_nums('exist')
        self.bus_upv_ex_num = get_bus_nums('upv_ex')
        self.bus_solar_can_num = get_bus_nums('upv_can')
        self.bus_wind_ex_num = get_bus_nums('wind_ex')
        self.bus_hydro_ex_num = get_bus_nums('hydro_ex')
        self.bus_wind_can_num = get_bus_nums('wind_can')
        self.bus_es_can_num = get_bus_nums('storage_cand')
        self.bus_ll_ng_num  = get_bus_nums('large_load_ng')
        #self.bus_es_can_yr_num = get_bus_nums('storage_cand_year')

        # For line_bus_num, directly use pandas' capabilities to create the tuple
        self.line_bus_num = tuple(zip(branch_df['Line_Number'], branch_df['From_Bus_Number'], branch_df['To_Bus_Number']))

        # For bus_gen_num, directly assign the DataFrame slice
        self.bus_gen_num = gen_df[['Bus_num', 'Gen_num']]

    def plot_load_profile(self,fig,ax,load_forecast):
        '''Plot load profile for power system data page'''        
        load_df = self.load_data[self.index('load')]
        #fig, ax = plt.subplots(1, 1)
        #set index to datetime
        
        #load_df.set_index('datetime')
        # Convert 'datetime' column to datetime type
        load_df['datetime'] = pd.to_datetime(load_df['datetime'])
        
        # Filter load_df for first year
        all_years = np.unique(load_df['datetime'].dt.year)
        load_df = load_df[load_df['datetime'].dt.year == all_years[0]]
        
        load_df[load_forecast].plot(x='datetime', y=load_forecast, ax=ax, color='tab:green', linewidth=0.25)
                
        # Set title and labels
        ax.set_title("System-wide Load Profile", fontsize=9, fontweight='bold')
        #ax.set_xlabel("Time (h)", fontsize=12)
        ax.set_ylabel("Load (MW)", fontsize=7)
        
        # Improve x-axis date formatting
        ax.xaxis.set_major_formatter(mdates.DateFormatter('%b'))
        fig.autofmt_xdate()  # Rotate date labels
        
        # Add grid lines
        ax.grid(True, which='both', linestyle='--', linewidth=0.15)
        
        # Remove margins
        ax.margins(0)
        
        # Set tighter layout
        # Set tighter layout
        ax.relim()  # Recalculate limits
        ax.autoscale_view()  # Autoscale the view
        fig.tight_layout()  # Adjust layout
        fig.tight_layout()
        
    def plot_load_profile_plotly(self, load_forecast):
        '''Plot load profile for power system data page using plotly (optional)'''        
        load_df = self.load_data[self.index('load')]
        
        # Convert 'datetime' column to datetime type
        load_df['datetime'] = pd.to_datetime(load_df['datetime'])
        
        # Filter load_df for first year
        all_years = np.unique(load_df['datetime'].dt.year)
        load_df = load_df[load_df['datetime'].dt.year == all_years[0]]
        
        # Create a Plotly figure
        fig = go.Figure()
        
        # Add the load forecast line to the figure
        fig.add_trace(go.Scatter(
            x=load_df['datetime'],
            y=load_df[load_forecast],
            mode='lines',
            name=load_forecast,
            line=dict(color='green', width=0.45)
        ))
        
        # Set title and labels
        fig.update_layout(
            title={
                'text': "System-wide Hourly Base Load Profile",
                'y':0.9,
                'x':0.5,
                'xanchor': 'center',
                'yanchor': 'top',
                'font': dict(size=14, family='Arial', color='black')
            },
            yaxis_title="Load (MW)",
            xaxis_title="Time (h)",
            xaxis=dict(
                tickformat='%b',
                title_font=dict(size=12),
                tickfont=dict(size=10)
            ),
            yaxis=dict(
                title_font=dict(size=12),
                tickfont=dict(size=10)
            ),
            margin=dict(l=40, r=40, t=40, b=40),
            plot_bgcolor='white'
        )
        
        # Add grid lines
        fig.update_xaxes(showgrid=True, gridwidth=0.35, gridcolor='lightgrey')
        fig.update_yaxes(showgrid=True, gridwidth=0.35, gridcolor='lightgrey')
        
        # Show the figure
        #fig.show()
    
    def current_generation_mix_piechart(self, fig, ax):
        '''Show current generation mix via piechart'''
        gen_df = self.load_data[self.index('gen')]
        gen_df = gen_df[gen_df['Cap'] != 0]
        
        pivot_gen_df = gen_df.pivot_table(index='Tech', values='Cap', aggfunc='sum')
        rv = ExplanResultsViewer(self)
        color_array = [rv.color_tech(c) for c in pivot_gen_df.index]
        
        # Plot the pie chart with percentages
        wedges, texts, autotexts = ax.pie(
            pivot_gen_df['Cap'], 
            colors=color_array, 
            startangle=90, 
            autopct='%1i%%',  # Format for percentages
            textprops=dict(color="k"),  # Text color for better visibility
            pctdistance=1.25
        )
        
        # Create a compact legend at the bottom
        ax.legend(wedges, pivot_gen_df.index, loc="center", bbox_to_anchor=(0.5, -0.3), 
                fontsize='small', ncol=3, frameon=False)

        ax.set_title('Current Generation Mix',fontsize='small',fontweight = 'bold')
        

        
    def create_network_diagram(self,fig,ax,use_map):
        import networkx as nx  # lazy import: only used for GUI visualization, never in HPC batch runs
        # Create an empty graph
        G = nx.Graph()
    
        branch_df = self.load_data[self.index('branch')]
        bus_df = self.load_data[self.index('bus')]
        
        # Add nodes to the graph
        for bus in bus_df.index:
            bus_name =  bus_df['Bus_name'][bus]  
            latitude = bus_df['LAT'][bus]  
            longitude = bus_df['LON'][bus] 
    
            # Add branch as a node to the graph
            G.add_node(bus_name, pos=(longitude, latitude))
    
           # Add edges
        for branch in branch_df.index:
            from_node = branch_df['From_Bus_Name'][branch]
            to_node = branch_df['To_Bus_Name'][branch]
            
            G.add_edge(from_node, to_node, weight=10)
        
        if use_map:
            # Calculate the center of the map based on bus locations
            pass
            '''
            center_latitude = bus_df['LAT'].mean()
            center_longitude = bus_df['LON'].mean()
            
            # Create a basemap centered on the calculated center
            offset=6
            m = Basemap(
               projection='aea',
               lat_0=center_latitude,
               lon_0=center_longitude,
               llcrnrlon=center_longitude - offset,
               llcrnrlat=center_latitude - offset,
               urcrnrlon=center_longitude + offset,
               urcrnrlat=center_latitude + offset,
               resolution='i',
               suppress_ticks=True)
            
    
        
        
            # Create a figure and axis
            #fig, ax = plt.subplots()
        
            # Draw the basemap
            # Set the map style
            m.drawcoastlines(linewidth=0.5)
            m.drawcountries(linewidth=0.5)
            m.fillcontinents(color='lightgray', lake_color='white')
            # Draw state boundaries
            m.drawstates(linewidth=0.5)
            
            # Draw terrain
            m.etopo(scale=0.5, alpha=0.5)
        
            # Convert node positions to basemap coordinates
            pos = nx.get_node_attributes(G, 'pos')
            pos = {node: m(pos[node][0], pos[node][1]) for node in pos}
            '''
        else:
            # Use default positions if Basemap is not used
            pos = nx.spring_layout(G)
            
        # Draw the network diagram
        nx.draw_networkx(G, pos, with_labels=True, node_size=100, font_size=8, ax=ax)
        #fig.show()
        # Save the figure as a PNG file
        #plt.savefig('network_diagram.png', format='png')
        #plt.show()
        
    
    def add_candidate_tech(self, tech, storage):
        """
        Add candidate technology selection from user to the database
 
        tech - candidate tech characteristics in dict form
 
        """
 
        techF = pd.DataFrame(columns=self.load_data[self.index('tech')].columns)
        genF = pd.DataFrame(columns=self.load_data[self.index('gen')].columns)
        storageF = pd.DataFrame(columns=self.load_data[self.index('storage')].columns)
 
        existing_genF = self.load_data[self.index('gen')][~self.load_data[self.index('gen')]['Gen_name'].str.endswith('_Cand')]
 
        existing_genF['Gen_num'] = existing_genF['Gen_num'] + existing_genF['Gen_num'].iloc[-1]
        existing_genF['Gen_name'] = [f"{name.split('_')[0]}_{name.split('_')[1]}_{tech['Name']}_Cand"
                                     if '_' in name else name for name in existing_genF['Gen_name']]
        existing_genF['Tech'] = [f"{tech['Name']}_Cand"]*len(existing_genF.index)
        existing_genF['Cap'] = [0]*len(existing_genF.index)
        existing_genF['MinCap'] = [0]*len(existing_genF.index)
        existing_genF['CandCap'] = [tech['Candidate Capacity']]*len(existing_genF.index)
        existing_genF['PlannedYr'] = [0]*len(existing_genF.index)
        existing_genF['RetYr'] = [0]*len(existing_genF.index)
        existing_genF['CapCred'] = [tech['Capacity Credit']]*len(existing_genF.index)
        existing_genF['LeadTime'] = [tech['Lead Time']]*len(existing_genF.index)
        existing_genF['YearAvail'] = [tech['Deployable Year']]*len(existing_genF.index)
        existing_genF['HR'] = [0]*len(existing_genF.index)
        existing_genF['FOM'] = [0]*len(existing_genF.index)
        existing_genF['VOM'] = [0]*len(existing_genF.index)
        existing_genF['PTC'] = [tech['PTC Credit']]*len(existing_genF.index)
        existing_genF['ITC'] = [tech['ITC Credit']]*len(existing_genF.index)
        existing_genF['Lifetime'] = [tech['Lifetime']]*len(existing_genF.index)
        existing_genF['Ramp'] = [tech['Ramp Rate']]*len(existing_genF.index)
        existing_genF['FOR'] = [0]*len(existing_genF.index)
        existing_genF['CO2'] = [0]*len(existing_genF.index)
        existing_genF['SO2'] = [0]*len(existing_genF.index)
        existing_genF['NO2'] = [0]*len(existing_genF.index)
 
        tech_dict = {
            'Num': len(self.load_data[self.index('tech')]),
            'Tech': tech['Name'] + '_Cand',
            'Tech_Name': tech['Name'] + '(New)',
            'ID': f"{len(self.load_data[self.index('tech')])}_{tech['Name']}_Cand",
            'Tech_Num': len(self.load_data[self.index('tech')]),
            'Lead_Time': tech['Lead Time'],
            'CandCap': tech['Candidate Capacity'],
            'RampRate': tech['Ramp Rate'],
            'FOM': None,
            'VOM': None,
            'PTC': tech['PTC Credit'],
            'ITC': tech['ITC Credit'],
            'CapCred': tech['Capacity Credit'],
            'Lifetime': tech['Lifetime']
        }
 
        self.load_data[self.index('gen')] = pd.concat([self.load_data[self.index('gen')], existing_genF], ignore_index=True)
        self.load_data[self.index('tech')] = pd.concat([self.load_data[self.index('tech')], pd.DataFrame(tech_dict, index=[0])], ignore_index=True)
 
        if storage:
            storageF = existing_genF[['Gen_num', 'Gen_name', 'Tech', 'Tech_num']]
            storageF['RTE'] = [tech['RTE']]*len(existing_genF.index)
            storageF['Charge_Eff'] = [0]*len(existing_genF.index)
            storageF['Discharge_Eff'] = [0]*len(existing_genF.index)
            storageF['Duration'] = [0]*len(existing_genF.index)
            storageF['Min_Duration'] = [tech['Min Duration']]*len(existing_genF.index)
            storageF['Max_Duration'] = [tech['Max Duration']]*len(existing_genF.index)
 
            self.load_data['STORAGE'] = pd.concat([self.load_data[self.index('storage')], storageF])

        print(self.load_data[self.index('gen')]['Gen_name'])

        
    def construct_load_blocks(self):
        """
        Construct load blocks (time steps) based on user input 
        WARNING: Not all selections work!
        """
        load_df = self.load_data[self.index('load')]

        
        load_df["datetime"] = pd.to_datetime(
            load_df["datetime"], format='mixed')#, infer_datetime_format=True
        load_df["day"] = pd.to_datetime(
            load_df["day"], format='mixed').dt.date#, infer_datetime_format=True
        load_df["hour"] = pd.to_datetime(
            load_df["datetime"], format='mixed').dt.hour#, infer_datetime_format=True
        
        
        #load_df["day"] = load_df["datetime"].dt.date
        #load_df["hour"] = load_df["datetime"].dt.hour
        #load_df["day_of_week"] = load_df["datetime"].dt.weekday+1

        load_df['month'] = pd.DatetimeIndex(
            load_df["datetime"]).month

        years = np.unique(load_df['year'].values)
        self.set_years_hours(self.years)
        #If entire load forecast is provided (e.g. all years are provided)
        try:
            if len(years) > 1:
                if self.block_selection.lower() == 'repr_weeks_chrono_linked':
                    raise NotImplementedError('Repr_Weeks_Chrono_Linked supports only a single-year load '
                                              'profile (load.csv with one year).')
    
                if self.block_selection.lower() == 'Peak_day'.lower():
                    sim_block = pd.DataFrame()
                    dt_info = pd.DataFrame()
    
                    for y in self.years:
                        # load for year y
                        load_df_y = load_df.loc[load_df['year'] == y]
    
                        # find peak value & select the day                   
                        peak_day = load_df_y.loc[load_df_y[self.load_forecast] ==
                                                 np.max(load_df_y[self.load_forecast])]['day'].values[0]
    
                        peak_day_profile = load_df_y.loc[load_df_y['day'] == peak_day]
    
                        # RETURN the block(s) to be simulated
                        sim_block[str(
                            y)] = peak_day_profile[self.load_forecast].values
                        dt_info[str(
                            y)] = peak_day_profile['datetime'].values
                        season_num = 1
                        hour_duration=365
                        s_i_weight = {}
                        for s in range(season_num+1):
                            for i in range(24+1):
                                if s != 0:
                                    s_i_weight[s,i] = 365
                        season_time_duration = s_i_weight
                        #dt_info = None
    
                elif self.block_selection.lower() == 'Peak_week'.lower():
                    sim_block = pd.DataFrame()
                    dt_info = pd.DataFrame()
                    for y in years:
                        # load for year y
                        load_df_y = load_df.loc[load_df['year'] == y]
                        # find peak value & select the day 
                        peak_day = load_df_y.loc[load_df_y[self.load_forecast] ==
                                                 np.max(load_df_y[self.load_forecast])]['day'].values[0]
                        # find week number
                        weekday = peak_day.isoweekday()
    
                        start_of_week = peak_day - \
                            datetime.timedelta(days=weekday)
    
                        week_dates = [start_of_week +
                                      datetime.timedelta(days=d) for d in range(7)]
    
                        peak_week_profile = pd.concat(
                            [load_df_y.loc[load_df_y['day'] == week_dates[i]] for i in range(np.size(week_dates))])
    
                        sim_block[str(
                            y)] = peak_week_profile[self.load_forecast].values
                        dt_info[str(
                            y)] = peak_week_profile['datetime'].values
    
                elif self.block_selection.lower() == 'Peak_month'.lower():
                    sim_block = pd.DataFrame()
                    dt_info = pd.DataFrame()
                    for y in years:
                        # load for year y
                        load_df_y = load_df.loc[load_df['year'] == y]
                        # find peak value & select the day 
                        peak_day = load_df_y.loc[load_df_y[self.load_forecast] ==
                                                 np.max(load_df_y[self.load_forecast])]['day'].values[0]
                        # find month number
                        month_num = peak_day.month
    
                        peak_month_profile = load_df_y.loc[load_df_y['month'] == month_num]
    
                        sim_block[str(
                            y)] = peak_month_profile[self.load_forecast].values
                        dt_info[str(
                            y)] = peak_month_profile['datetime'].values
    
                elif self.block_selection.lower() == 'Typical_Week_Month'.lower():
                    print('TODO')
                elif self.block_selection.lower() == 'Peak_Week_Season'.lower():
                    # print('TODO')
                    sim_block = pd.DataFrame()
                    dt_info = pd.DataFrame()
                    seasons = [1, 1, 2, 2, 2,
                               3, 3, 3, 4, 4, 4, 1]
                    month_to_season = dict(
                        zip(range(1, 13), seasons))
                    load_df['s'] = load_df['month'].map(
                        month_to_season)
                    for y in years:
                        # load for year y
                        load_df_y = load_df.loc[load_df['year'] == y]
                        all_season_load = []
                        all_season_dtime = []
                        for s in np.unique(seasons):
                            load_df_y_s = load_df_y.loc[load_df_y['s'] == s]
                            # find peak value & select week
                            peak_day = load_df_y_s.loc[load_df_y_s[self.load_forecast] ==
                                                       np.max(load_df_y_s[self.load_forecast])]['day'].values[0]
                            # find week number
                            weekday = peak_day.isoweekday()
    
                            start_of_week = peak_day - \
                                datetime.timedelta(days=weekday)
    
                            week_dates = [start_of_week +
                                          datetime.timedelta(days=d) for d in range(7)]
    
                            peak_week_profile = pd.concat(
                                [load_df_y_s.loc[load_df_y_s['day'] == week_dates[i]] for i in range(np.size(week_dates))])
                            all_season_load.extend(
                                peak_week_profile[self.load_forecast].values)
                            all_season_dtime.extend(
                                peak_week_profile['datetime'].values)
    
                        sim_block[str(y)] = all_season_load
                        dt_info[str(y)] = all_season_dtime
                        hour_duration = [
                            13.0357, 13.0357, 13.0357, 13.0357]
                        season_num = 4
    
                elif self.block_selection.lower() in ('repr_weeks', 'repr_weeks_linked'):
                    
                    sim_block = pd.DataFrame()
                    dt_info = pd.DataFrame()

                    load_df1 = load_df.set_index(
                        'datetime') 
                    self.set_years_hours(self.years)
                    for y in self.years: 
                        load_df_y = load_df1.loc[load_df1['year'] == y]
    
                        seasons = [1, 1, 2, 2, 2,
                                   3, 3, 3, 4, 4, 4, 1]
                        month_to_season = dict(
                            zip(range(1, 13), seasons))
                        
                        load_df_y['s'] = load_df_y['month'].map(
                            month_to_season)
    
                        load_df_y['day_of_week'] = load_df_y['day'].apply(
                            date.isoweekday)
    
                        load_df_y_pivot = load_df_y.pivot_table(index=['day_of_week', 'hour', 's'], values=[
                            self.load_forecast], aggfunc='mean')
                        # find peak summer week
                        load_df_y_summer = load_df_y.loc[load_df_y['s'] == 3]
    
                        # find peak value
                        peak_day_hr = load_df_y_summer.loc[load_df_y_summer[self.load_forecast]
                                                           == np.max(load_df_y_summer[self.load_forecast])].index
                        # select the day
                        peak_day = load_df_y_summer.loc[load_df_y_summer[self.load_forecast] ==
                                                        np.max(load_df_y_summer[self.load_forecast])]['day'].values[0]
                        # find week number
                        week_of_num = peak_day.isocalendar()
    
                        weekday = peak_day.isoweekday()
    
                        start_of_week = peak_day - \
                            datetime.timedelta(days=weekday)
    
                        week_dates = [start_of_week +
                                      datetime.timedelta(days=d) for d in range(7)]
                        peak_week_profile = pd.concat(
                            [load_df_y_summer.loc[load_df_y_summer['day'] == week_dates[i]] for i in range(np.size(week_dates))])
    
                        # put together peak week + average weeks
                        load_df_y_pivot = load_df_y_pivot.reset_index()
                        sim_block[str(y)] = pd.concat([load_df_y_pivot.loc[load_df_y_pivot['s'] == 1][self.load_forecast],
                                                       load_df_y_pivot.loc[load_df_y_pivot['s']
                                                                           == 2][self.load_forecast],
                                                       load_df_y_pivot.loc[load_df_y_pivot['s']
                                                                           == 3][self.load_forecast],
                                                       load_df_y_pivot.loc[load_df_y_pivot['s']
                                                                           == 4][self.load_forecast],
                                                       peak_week_profile[self.load_forecast]], ignore_index=True)              
                    hour_duration = [
                        13.0357, 13.0357, 12.0357, 13.0357, 1]
                    season_num = 5
                    
                    s_i_weight = {}
                    for s in range(season_num+1):
                        for i in range(168+1):
                            if s==1 or s==2 or s==4:
                                s_i_weight[s,i] = 13.0357
                            elif s==3:
                                s_i_weight[s,i] = 12.0357
                            elif s==5:
                                s_i_weight[s,i] = 1
                    
                    season_time_duration = s_i_weight
                    
                    dt_info = None

                elif self.block_selection.lower() == 'Full_Year'.lower():
    
                    if len(self.years) == 1:
                        sim_block = pd.DataFrame()
                        dt_info = pd.DataFrame()
                        seasons = [1, 1, 2, 2, 2,
                                   3, 3, 3, 4, 4, 4, 1]
                        month_to_season = dict(
                            zip(range(1, 13), seasons))
                        load_df['s'] = load_df['month'].map(
                            month_to_season)
                        for y in self.years:
                            # load for year y
                            load_df_y = load_df.loc[load_df['year'] == y]
    
                            sim_block[str(
                                y)] = load_df_y[self.load_forecast].values
                            # peak_week_profile['datetime'].values
                            dt_info[str(
                                y)] = load_df_y['datetime'].values
                            season_time_duration = 1 #weight is 1 hour
                    else:
                        raise Exception(
                            "Can only select one simulation year if 8760 time steps are chosen")
    
                    hour_duration = [1.0, 1, 1, 1]
                    season_num = 4
                elif self.block_selection.lower() == 'Full_Year_MY'.lower():
    
                    sim_block = pd.DataFrame()
                    dt_info = pd.DataFrame()
                    
                    # load_df = load_df.set_index(['datetime'])
                    # seasons = ['winter','spring','summer','fall']
                    seasons = [1, 1, 2, 2, 2,
                               3, 3, 3, 4, 4, 4, 1]
                    month_to_season = dict(
                        zip(range(1, 13), seasons))
                    load_df['s'] = load_df['month'].map(
                        month_to_season)
                    for y in self.years:
                        # load for year y
                        load_df_y = load_df.loc[load_df['year'] == y]
                        # remove leap day for now
                        load_df_y = load_df_y[~((load_df_y['datetime'].dt.day == 29) & (
                            load_df_y['datetime'].dt.month == 2))]
                        sim_block[str(
                            y)] = load_df_y[self.load_forecast].values
                        # peak_week_profile['datetime'].values
                        dt_info[str(
                            y)] = load_df_y['datetime'].values
    
                    hour_duration = [1.0, 1, 1, 1]
                    season_num = 4
                elif self.block_selection.lower() == 'Seasonal_blocks'.lower():
                    
                    '''
                    Develop seasonal blocks..
                    
                    for each season --> partition into 
                        12AM-6AM
                        6AM-10AM
                        10AM-2PM
                        2PM-6PM
                        6PM-12AM
                    then add one peak block...
                        12AM-6AM
                        6AM-10AM
                        10AM-2PM
                        2PM-6PM
                        6PM-12AM 
                    TOTAL: 25 operating conditions/year
                    
                    '''
                    sim_block = pd.DataFrame()
                    dt_info = pd.DataFrame()
                    
                    load_df1 = load_df.set_index(
                        'datetime') 
                    for y in self.years:
                        load_df_y = load_df1.loc[load_df1['year'] == y]
                        seasons = [1, 1, 2, 2, 2,
                                   3, 3, 3, 4, 4, 4, 1]
                        month_to_season = dict(
                            zip(range(1, 13), seasons))
                  
                        load_df_y['s'] = load_df_y['month'].map(
                            month_to_season)
                        
                        hours_b = [0,0,0,0,0,0,0,1,1,1,1,2,2,2,2,3,3,3,3,4,4,4,4,4]
                        hour_to_block = dict(
                            zip(range(0,24), hours_b))
                        load_df_y['block'] = load_df_y['hour'].map(
                            hour_to_block)
        
                        load_df_y['day_of_week'] = load_df_y['day'].apply(
                            date.isoweekday)
        
                        load_df_y_pivotc = load_df_y.pivot_table(index=['s','block'], values=[
                            self.load_forecast], aggfunc='count').to_dict()
                        peak_block = {(5,0):7,(5,1):4,(5,2):4,(5,3):4,(5,4):4}
                        s_i_weight = load_df_y_pivotc[self.load_forecast] | peak_block
                        
                        load_df_y_pivot = load_df_y.pivot_table(index=['block', 's'], values=[
                            self.load_forecast], aggfunc='mean') #'day_of_week'
                        
                        #now add peak conditions
                        # find peak summer week
                        load_df_y_summer = load_df_y.loc[load_df_y['s'] == 3]
                        # find peak value
                        peak_day_hr = load_df_y_summer.loc[load_df_y_summer[self.load_forecast]
                                                           == np.max(load_df_y_summer[self.load_forecast])].index
                        # select the day
                        peak_day = load_df_y_summer.loc[load_df_y_summer[self.load_forecast] ==
                                                        np.max(load_df_y_summer[self.load_forecast])]['day'].values[0]
                        #find hourly profile
                        peak_week_profile = pd.concat(
                            [load_df_y_summer.loc[load_df_y_summer['day'] == peak_day]])
                        peak_week_profile_pivot = peak_week_profile.pivot_table(index=['block', 's'], values=[
                            self.load_forecast], aggfunc='mean')
                        # put together peak block + season blocks
                          
                            #if y == self.years[0]:
                        load_df_y_pivot = load_df_y_pivot.reset_index()
                        
                        sim_block[str(y)] = pd.concat([load_df_y_pivot.loc[load_df_y_pivot['s'] == 1][self.load_forecast],
                                                       load_df_y_pivot.loc[load_df_y_pivot['s']
                                                                           == 2][self.load_forecast],
                                                       load_df_y_pivot.loc[load_df_y_pivot['s']
                                                                           == 3][self.load_forecast],
                                                       load_df_y_pivot.loc[load_df_y_pivot['s']
                                                                           == 4][self.load_forecast],
                                                       peak_week_profile_pivot[self.load_forecast]], ignore_index=True)
                       # else:
                          #  idx = np.where(
                           #     np.array(self.years) == y)[0][0]
                           # prev_y = self.years[idx-1]
                           # sim_block[str(y)] = (
                           #     1+(self.year_gap*self.load_growth/100))*sim_block[str(prev_y)]
    
                    hour_duration = [
                        13.0357, 13.0357, 12.0357, 13.0357, 1]#Check validity
                    season_time_duration = s_i_weight
                    #time_duration = [7,4,4,4,4,7,4,4,4,4,7,4,4,4,4,7,4,4,4,4,7,4,4,4,4]
                    season_num = 5
                    dt_info = None
                else:
                    raise Exception(
                        "Invalid selection")
                    
            else:
                # For RTS-GMLC only (or similar test case)...make the forecasted load profiles for future years
                if self.block_selection.lower() == 'Seasonal_blocks'.lower():
                    '''
                    Develop seasonal blocks..
                    
                    for each season --> partition into 
                        12AM-6AM
                        6AM-10AM
                        10AM-2PM
                        2PM-6PM
                        6PM-12AM
                    then add one peak block...
                        12AM-6AM
                        6AM-10AM
                        10AM-2PM
                        2PM-6PM
                        6PM-12AM 
                    TOTAL: 25 operating conditions/year
                    
                    '''
                    sim_block = pd.DataFrame()
                    dt_info = pd.DataFrame()
                    
                    load_df1 = load_df.set_index(
                        'datetime') 
                    load_df_y = load_df1
                    seasons = [1, 1, 2, 2, 2,
                               3, 3, 3, 4, 4, 4, 1]
                    month_to_season = dict(
                        zip(range(1, 13), seasons))
              
                    load_df_y['s'] = load_df_y['month'].map(
                        month_to_season)
                    
                    hours_b = [0,0,0,0,0,0,0,1,1,1,1,2,2,2,2,3,3,3,3,4,4,4,4,4]
                    hour_to_block = dict(
                        zip(range(0,24), hours_b))
                    load_df_y['block'] = load_df_y['hour'].map(
                        hour_to_block)
    
                    load_df_y['day_of_week'] = load_df_y['day'].apply(
                        date.isoweekday)
    
                    load_df_y_pivotc = load_df_y.pivot_table(index=['s','block'], values=[
                        self.load_forecast], aggfunc='count').to_dict()
                    peak_block = {(5,0):7,(5,1):4,(5,2):4,(5,3):4,(5,4):4}
                    s_i_weight = load_df_y_pivotc[self.load_forecast] | peak_block
                    
                    load_df_y_pivot = load_df_y.pivot_table(index=['block', 's'], values=[
                        self.load_forecast], aggfunc='mean') #'day_of_week', np.mean
                    
                    #now add peak conditions
                    # find peak summer week
                    load_df_y_summer = load_df_y.loc[load_df_y['s'] == 3]
                    # find peak value
                    peak_day_hr = load_df_y_summer.loc[load_df_y_summer[self.load_forecast]
                                                       == np.max(load_df_y_summer[self.load_forecast])].index
                    # select the day
                    peak_day = load_df_y_summer.loc[load_df_y_summer[self.load_forecast] ==
                                                    np.max(load_df_y_summer[self.load_forecast])]['day'].values[0]
                    #find hourly profile
                    peak_week_profile = pd.concat(
                        [load_df_y_summer.loc[load_df_y_summer['day'] == peak_day]])
                    peak_week_profile_pivot = peak_week_profile.pivot_table(index=['block', 's'], values=[
                        self.load_forecast], aggfunc='mean')
                    # put together peak block + season blocks
                    for y in self.years:  
                        if y == self.years[0]:
                            load_df_y_pivot = load_df_y_pivot.reset_index()
                            sim_block[str(y)] = pd.concat([load_df_y_pivot.loc[load_df_y_pivot['s'] == 1][self.load_forecast],
                                                           load_df_y_pivot.loc[load_df_y_pivot['s']
                                                                               == 2][self.load_forecast],
                                                           load_df_y_pivot.loc[load_df_y_pivot['s']
                                                                               == 3][self.load_forecast],
                                                           load_df_y_pivot.loc[load_df_y_pivot['s']
                                                                               == 4][self.load_forecast],
                                                           peak_week_profile_pivot[self.load_forecast]], ignore_index=True)
                        else:
                            idx = np.where(
                                np.array(self.years) == y)[0][0]
                            prev_y = self.years[idx-1]

                            years_since_base = self.year_gap_array[self.years.index(y)]
                            sim_block[str(y)] = (1 + self.load_growth) ** years_since_base * sim_block[str(self.years[0])]

                            #sim_block[str(y)] = (
                                #1+(self.year_gap_array[self.years.index(y)]*self.load_growth))*sim_block[str(prev_y)]
    
                    hour_duration = [
                        13.0357, 13.0357, 12.0357, 13.0357, 1]#Check validity
                    season_time_duration = s_i_weight
                    #time_duration = [7,4,4,4,4,7,4,4,4,4,7,4,4,4,4,7,4,4,4,4,7,4,4,4,4]
                    season_num = 5
                    dt_info = None
                
                elif self.block_selection.lower() == 'Peak_day'.lower():
                    sim_block = pd.DataFrame()
                    dt_info = pd.DataFrame()
    
                    # find peak value & select the day
                    peak_day = load_df.loc[load_df[self.load_forecast] ==
                                             np.max(load_df[self.load_forecast])]['day'].values[0]
    
                    peak_day_profile = load_df.loc[load_df['day'] == peak_day]
                    
                    for y in self.years:
                        # RETURN the block(s) to be simulated
                        if y == self.years[0]:
                            sim_block[str(
                                y)] = peak_day_profile[self.load_forecast].values
                            dt_info[str(
                                y)] = peak_day_profile['datetime'].values
                        else:
                            sim_block[str(
                                y)] = (1+(self.year_gap_array[self.years.index(y)]*self.load_growth))*peak_day_profile[self.load_forecast].values
                            dt_info[str(
                                y)] = peak_day_profile['datetime'].values
                    season_num=1
                    hour_duration=365
                    s_i_weight = {}
                    for s in range(season_num+1):
                        for i in range(24+1):
                            if s != 0:
                                s_i_weight[s,i] = 365
                    
                    season_time_duration = s_i_weight
                elif self.block_selection.lower() in ('repr_weeks', 'repr_weeks_linked'):
    
                    sim_block = pd.DataFrame()
                    dt_info = pd.DataFrame()
    
                    load_df1 = load_df.set_index(
                        'datetime') 
                    load_df_y = load_df1
    
                    seasons = [1, 1, 2, 2, 2,
                               3, 3, 3, 4, 4, 4, 1]
                    month_to_season = dict(
                        zip(range(1, 13), seasons))
    
                    load_df_y['s'] = load_df_y['month'].map(
                        month_to_season)
    
                    load_df_y['day_of_week'] = load_df_y['day'].apply(
                        date.isoweekday)
    
                    load_df_y_pivot = load_df_y.pivot_table(index=['day_of_week', 'hour', 's'], values=[
                        self.load_forecast], aggfunc='mean')
                    # find peak summer week
                    load_df_y_summer = load_df_y.loc[load_df_y['s'] == 3]
    
                    # find peak value - unused
                    peak_day_hr = load_df_y_summer.loc[load_df_y_summer[self.load_forecast]
                                                       == np.max(load_df_y_summer[self.load_forecast])].index
    
                    # select the day
                    peak_day = load_df_y_summer.loc[load_df_y_summer[self.load_forecast] ==
                                                    np.max(load_df_y_summer[self.load_forecast])]['day'].values[0]
    
                    # find week number
                    week_of_num = peak_day.isocalendar()
    
                    weekday = peak_day.isoweekday()
    
                    start_of_week = peak_day - \
                        datetime.timedelta(days=weekday)
    
                    week_dates = [start_of_week +
                                  datetime.timedelta(days=d) for d in range(7)]
                    peak_week_profile = pd.concat(
                        [load_df_y_summer.loc[load_df_y_summer['day'] == week_dates[i]] for i in range(np.size(week_dates))])
                    # Dates of the peak week (chronological), reused by
                    # ren_profile_par_adj so the peak-week renewable profiles
                    # come from the same days as the peak-week load.
                    self.repr_weeks_peak_dates = list(week_dates)

                    # put together peak week + average weeks
                    self.set_years_hours(self.years)
                    # Base (un-grown) block: 4 seasonal average weeks + peak week.
                    load_df_y_pivot = load_df_y_pivot.reset_index()
                    base_block = pd.concat([load_df_y_pivot.loc[load_df_y_pivot['s'] == 1][self.load_forecast],
                                            load_df_y_pivot.loc[load_df_y_pivot['s'] == 2][self.load_forecast],
                                            load_df_y_pivot.loc[load_df_y_pivot['s'] == 3][self.load_forecast],
                                            load_df_y_pivot.loc[load_df_y_pivot['s'] == 4][self.load_forecast],
                                            peak_week_profile[self.load_forecast]], ignore_index=True)
                    # Scale ALL years by compounded growth from the anchor year,
                    # identical to the Repr_3Days and Full_Year branches:
                    #   growth = (1 + load_growth) ** (y - anchor),
                    #   anchor = load_base_year if set, else years[0].
                    # (Previously the first year was left un-grown and later years
                    # used year_gap_array, so single-year runs had no growth and
                    # disagreed with find_system_peak / find_system_energy.)
                    _anchor = self.load_base_year if self.load_base_year is not None else self.years[0]
                    for y in self.years:
                        sim_block[str(y)] = (1 + self.load_growth) ** (y - _anchor) * base_block

                            #sim_block[str(y)] = (
                              #  1+(self.year_gap_array[self.years.index(y)]*self.load_growth))*sim_block[str(prev_y)]#self.load_growth/100))*sim_block[str(prev_y)]
    
                    hour_duration = [
                        13.0357, 13.0357, 12.0357, 13.0357, 1]
                    
                    
                    season_num = 5
                    
                    s_i_weight = {}
                    for s in range(season_num+1):
                        for i in range(168+1):
                            if s==1 or s==2 or s==4:
                                s_i_weight[s,i] = 13.0357
                            elif s==3:
                                s_i_weight[s,i] = 12.0357
                            elif s==5:
                                s_i_weight[s,i] = 1
                    
                    season_time_duration = s_i_weight
                    dt_info = None

                elif self.block_selection.lower() == 'repr_weeks_chrono_linked':
                    # One real (chronological) week per season s = 1..4, chosen by
                    # _select_chrono_weeks, + the actual peak summer week (s = 5),
                    # 168 h each.  Weights n_s = season days (excl. peak week) / 7,
                    # peak week 1; sum_s 168 n_s + 168 = hours in the data year.
                    # Load of week s is scaled by
                    #   k_s = E_s / (n_s * E_week_s)
                    # (E_s = season-s load energy excl. peak-week days), so seasonal
                    # load energy is exact (as change (x) for Repr_3Days).  The
                    # renewable profiles are taken from the same dates, unscaled
                    # (ren_profile_par_adj).
                    sim_block = pd.DataFrame()
                    seasons = [1, 1, 2, 2, 2, 3, 3, 3, 4, 4, 4, 1]
                    month_to_season = dict(zip(range(1, 13), seasons))
                    load_dfc = load_df.copy()
                    load_dfc['s'] = load_dfc['month'].map(month_to_season)
                    # Peak week: same rule as Repr_Weeks(_Linked) above.
                    load_dfc_summer = load_dfc.loc[load_dfc['s'] == 3]
                    peak_day = load_dfc_summer.loc[load_dfc_summer[self.load_forecast] ==
                                                   np.max(load_dfc_summer[self.load_forecast])]['day'].values[0]
                    start_of_week = peak_day - datetime.timedelta(days=peak_day.isoweekday())
                    self.repr_weeks_peak_dates = [start_of_week + datetime.timedelta(days=d) for d in range(7)]

                    chosen = self._select_chrono_weeks(load_dfc)
                    weeks = [chosen[s][0] for s in (1, 2, 3, 4)] + [list(self.repr_weeks_peak_dates)]
                    rep_weight, rep_scale = {}, {}
                    base_parts, block_dt = [], []
                    for s, wk in enumerate(weeks, start=1):
                        prof = load_dfc.loc[load_dfc['day'].isin(wk)].sort_values('datetime')
                        if len(prof) != 168:
                            raise ValueError(f'Repr_Weeks_Chrono_Linked: block {s} has {len(prof)} load hours; expected 168')
                        if s <= 4:
                            n_s = chosen[s][1]
                            peak_set = set(self.repr_weeks_peak_dates)
                            in_season = load_dfc.loc[(load_dfc['s'] == s) & (~load_dfc['day'].isin(peak_set))]
                            e_s = float(in_season[self.load_forecast].sum())
                            e_w = float(prof[self.load_forecast].sum())
                            rep_weight[s] = n_s
                            rep_scale[s] = e_s / (n_s * e_w)
                        else:
                            rep_weight[s] = 1.0
                            rep_scale[s] = 1.0
                        base_parts.append(rep_scale[s] * prof[self.load_forecast].to_numpy(dtype=float))
                        block_dt.extend(list(pd.DatetimeIndex(prof['datetime'])))
                        print(f'Repr_Weeks_Chrono_Linked block {s}: {wk[0]} to {wk[-1]}, '
                              f'weight {rep_weight[s]:.4f}, load scale k_s = {rep_scale[s]:.4f}')
                    base_block = pd.Series(np.concatenate(base_parts))
                    _hours = 168 * sum(rep_weight.values())
                    if abs(_hours - 24 * load_dfc['day'].nunique()) > 1e-6:
                        raise ValueError(f'Repr_Weeks_Chrono_Linked weights cover {_hours} h; '
                                         f"expected {24 * load_dfc['day'].nunique()}")
                    self.repr_weeks_chrono_dates = {s: list(wk) for s, wk in enumerate(weeks, start=1)}
                    self.repr_weeks_chrono_dt = block_dt
                    self.repr_weeks_chrono_weights = dict(rep_weight)
                    self.repr_weeks_chrono_load_scale = dict(rep_scale)

                    self.set_years_hours(self.years)
                    _anchor = self.load_base_year if self.load_base_year is not None else self.years[0]
                    for y in self.years:
                        sim_block[str(y)] = (1 + self.load_growth) ** (y - _anchor) * base_block

                    hour_duration = [rep_weight[s] for s in (1, 2, 3, 4, 5)]
                    season_num = 5
                    s_i_weight = {}
                    for s in range(1, season_num + 1):
                        for i in range(168 + 1):
                            s_i_weight[s, i] = rep_weight[s]
                    season_time_duration = s_i_weight
                    dt_info = None

                elif self.block_selection.lower() in ('repr_3days_season', 'repr_3days_season_linked'):
                    sim_block = pd.DataFrame()
                    dt_info = pd.DataFrame()
                    seasons = [1, 1, 2, 2, 2, 3, 3, 3, 4, 4, 4, 1]
                    month_to_season = dict(zip(range(1, 13), seasons))
                    load_df['s'] = load_df['month'].map(month_to_season)

                    # --- build base year block ---
                    base_year = self.years[0]
                    load_df_base = load_df.copy() #load_df.loc[load_df['year'] == base_year].copy()
                    all_season_load = []
                    all_season_dtime = []

                    # Annual peak day (modelled separately as season 5, weight 1).
                    # Found before the season loop so it can be excluded from the
                    # seasonal energy and day count below (change (x)).
                    peak_day = load_df_base.loc[load_df_base[self.load_forecast] ==
                                                np.max(load_df_base[self.load_forecast])]['day'].values[0]
                    # Per-season repetition weight n_s and load scale k_s (change (x)):
                    #   n_s = (number of days in season s, excluding the peak day) / 3
                    #   k_s = (season-s load energy, excluding the peak day)
                    #         / (n_s * energy of the three representative days)
                    # so that n_s * sum_i k_s * L_rep[s, i] equals the season energy and
                    # sum_s 72 * n_s + 24 equals the hours in the data year (8,760).
                    # Previously every season used n_s = 30.431 and k_s = 1, which
                    # misstated annual load energy (+3.3 % on the 2045 study data).
                    rep_weight = {}
                    rep_scale = {}

                    for s in sorted(np.unique(seasons)):
                        load_df_s = load_df_base.loc[load_df_base['s'] == s]
                        #print(load_df_s)
                        # build daily matrix (rows = days, cols = 24h)
                        daily = []
                        day_keys = []
                        for day, g in load_df_s.groupby('day'):
                            
                            if len(g) == 24:
                                daily.append(g.sort_values('datetime')[self.load_forecast].values)
                                day_keys.append(day)
                        daily = np.array(daily)

                        reps = []
                        print(f'Season {s}, found {daily.shape[0]} full days for base year {base_year}')
                        if daily.shape[0] >= 3:
                            print(f'Using KMeans to find representative days for season {s}')
                            try:
                                km = KMeans(n_clusters=3, random_state=0).fit(daily)
                                centers = km.cluster_centers_
                                for c in range(3):
                                    idx = int(np.argmin(np.linalg.norm(daily - centers[c], axis=1)))
                                    reps.append(day_keys[idx])
                            except Exception as e:
                                logging.warning(f"KMeans failed for season {s} (fallback): {e}")
                                # fall through to quantile/fallback logic below

                        # If we didn't get 3 reps from kmeans (or never ran it), use peak-based fallback.
                        if len(reps) < 3:
                            if len(day_keys) > 0:
                                # daily might be empty or small; compute peaks where possible
                                daily_peaks = pd.Series({day_keys[i]: daily[i].max() for i in range(len(day_keys))})
                                top = daily_peaks.sort_values(ascending=False).index.tolist()

                                if len(top) == 0:
                                    # no full days with 24h values — fall back to any available day_keys (even if partial)
                                    reps = (day_keys * 3)[:3]
                                else:
                                    # repeat top entries to ensure length 3, but avoid an infinite loop
                                    reps = (top * 3)[:3]
                            else:
                                # No days at all for this season — skip season (or choose a more aggressive fallback)
                                logging.warning(f"No candidate days found for season {s} (year {y}); skipping this season")
                                continue  # skip to next season

                        # Final safety: ensure exactly 3 reps
                        if len(reps) == 0:
                            logging.error(f"No representative days found for season {s}")
                            raise ValueError(f"Insufficient data for season {s}: need at least 1 full day with 24 hours")
                        elif len(reps) > 3:
                            reps = reps[:3]
                        elif len(reps) < 3:
                            reps = (reps * 3)[:3]

                        rep_profiles = [load_df_s.loc[load_df_s['day'] == d].sort_values('datetime').iloc[:24]
                                        for d in reps]
                        rep_energy = float(sum(p[self.load_forecast].sum() for p in rep_profiles))
                        n_days_s = sum(1 for d in day_keys if d != peak_day)
                        season_energy = float(load_df_s.loc[load_df_s['day'] != peak_day, self.load_forecast].sum())
                        rep_weight[s] = n_days_s / 3.0
                        rep_scale[s] = season_energy / (rep_weight[s] * rep_energy) if rep_energy > 0 else 1.0
                        print(f'Season {s}: weight n_s = {rep_weight[s]:.4f} ({n_days_s} days excl. peak day), '
                              f'load scale k_s = {rep_scale[s]:.4f}')
                        for d_profile in rep_profiles:
                            all_season_load.extend(rep_scale[s] * d_profile[self.load_forecast].values)
                            all_season_dtime.extend(d_profile['datetime'].values)

                    # add annual peak day (unscaled; weight 1)
                    peak_profile = load_df_base.loc[load_df_base['day'] == peak_day].sort_values('datetime').iloc[:24]
                    all_season_load.extend(peak_profile[self.load_forecast].values)
                    all_season_dtime.extend(peak_profile['datetime'].values)

                    # store base year block
                    sim_block[str(base_year)] = all_season_load
                    dt_info[str(base_year)] = all_season_dtime
                    season_num = 5
                    # hour_weight (model.hour_weight) is not used by any constraint;
                    # kept consistent with season_time_weight.
                    hour_duration = [rep_weight[s] for s in (1, 2, 3, 4)] + [1.0]
                    self.repr_3days_weights = dict(rep_weight)
                    self.repr_3days_load_scale = dict(rep_scale)

                    # --- scale for future years using load growth ---
                    # --- scale ALL years using compounded growth from anchor ---
                    # _anchor = load_base_year if set, else falls back to years[0].
                    # Using y - _anchor gives true cumulative compounding and also
                    # handles single-year runs (years[1:] would be empty otherwise).
                    _anchor = self.load_base_year if self.load_base_year is not None else self.years[0]
                    for y in self.years:
                        years_since_base = y - _anchor
                        growth_factor = (1 + self.load_growth) ** years_since_base
                        sim_block[str(y)] = growth_factor * sim_block[str(base_year)]
                        # keep same dt_info
                        dt_info[str(y)] = all_season_dtime
                    
                    s_i_weight = {}
                    for s in range(season_num+1):
                        for i in range(72+1):
                            if s in (1, 2, 3, 4):
                                s_i_weight[s,i] = rep_weight[s]
                            elif s==5:
                                s_i_weight[s,i] = 1
                    
                    season_time_duration = s_i_weight

                elif self.block_selection.lower() == 'Full_Year'.lower():
                    # CJN fixed temporarily - 7/3
                    if len(self.years) == 1:
                        sim_block = pd.DataFrame()
                        dt_info = pd.DataFrame()
                        seasons = [1, 1, 2, 2, 2,
                                   3, 3, 3, 4, 4, 4, 1]
                        month_to_season = dict(
                            zip(range(1, 13), seasons))
                        load_df['s'] = load_df['month'].map(
                            month_to_season)
                        #for y in self.years:
                            # load for year y
                            #load_df_y = load_df.loc[load_df['year'] == y]
    
                        # Apply compounded growth from anchor year to the single
                        # planning year. When load_base_year is None, anchor
                        # defaults to years[0] and growth_factor = 1.0 (no change
                        # from pre-existing behaviour for configs that omit the key).
                        _anchor = self.load_base_year if self.load_base_year is not None else self.years[0]
                        _fy = self.years[0]
                        _growth_factor = (1 + self.load_growth) ** (_fy - _anchor)
                        sim_block[str(_fy)] = _growth_factor * load_df[self.load_forecast].values
                        dt_info[str(_fy)] = load_df['datetime'].values
                        
                        season_time_duration = 1 

                    else:
                        raise Exception(
                            "Can only select one simulation year if 8760 time steps are chosen")
    
                    hour_duration = [1.0, 1, 1, 1]
                    season_num = 4
                else:
                    raise Exception(
                            "Invalid selection")
        except Exception as e:
                print(e)        
                # Repr_Weeks_Chrono_Linked: do not swallow selection/validation
                # errors (other blocks keep the print-only behaviour).
                if self.block_selection.lower() == 'repr_weeks_chrono_linked':
                    raise

        self.load_blocks = sim_block
        self.dt_info = dt_info
        self.create_season_map()
        self.S = season_num
        self.hour_duration = hour_duration
        self.season_time_duration = season_time_duration


    def construct_regional_load_blocks(self):
        if self.block_selection.lower() == 'repr_weeks_chrono_linked':
            raise NotImplementedError('Repr_Weeks_Chrono_Linked is not implemented for regional load growth (regional_load_growth_option).')

        load_df = self.load_data[self.index('load')]
        bus_df  = self.load_data[self.index('bus')]
        regions = list(self.regional_load_growth.keys())
        shares  = (bus_df.groupby('Region')['Load_share'].sum().astype(float) / 100.0)
        y0 = self.years[0]

        # Save and temporarily override years and growth to build a clean base block
        orig_years   = list(self.years)
        orig_growth  = self.load_growth

        try:
            # Parameters used to calculate base-year blocks using existing construct_load_blocks()
            self.years = [y0]
            self.set_years_hours(self.years)     
            self.load_growth = 0.0               

            # Build the standard system-wide blocks for y0
            self.construct_load_blocks()         
            base_block = self.load_blocks[str(y0)].values
            dt_info = self.dt_info
            S = self.S
            hour_duration = self.hour_duration
            season_time_duration = self.season_time_duration

        finally:
            # Restore full horizon and growth, and recompute gaps for the full list
            self.years = orig_years
            self.set_years_hours(self.years)
            self.load_growth = orig_growth

        # Build a block per region across all years using compounded growth
        regional_blocks = {}
        for r in regions:
            g = float((self.regional_load_growth or {}).get(r, 0.0))
            share_r = float(shares.get(r, 0.0))

            cols = []
            for y in self.years:
                gap = y - y0
                col = base_block * share_r * ((1.0 + g) ** gap)
                cols.append(pd.Series(col))

            sim_block_r = pd.concat(cols, axis=1)
            sim_block_r.columns = [str(y) for y in self.years]
            regional_blocks[r] = sim_block_r

        # Output
        self.regional_load_blocks = regional_blocks
        self.dt_info = dt_info
        self.S = S
        self.hour_duration = hour_duration
        self.season_time_duration = season_time_duration


    def find_system_peak(self):
        '''
        Determines the annual system peak

        Returns
        -------
        peak_pivot : Dictionary of annual peak

        '''
        load_df = self.load_data[self.index('load')]
        years = np.unique(load_df['year'].values)
        if len(years) > 1:
            
            load_df["datetime"] = pd.to_datetime(
                load_df["datetime"], format='mixed')#, infer_datetime_format=True
            load_df["day"] = pd.to_datetime(
                load_df["day"], format='mixed').dt.date#, infer_datetime_format=True
            load_df["hour"] = pd.to_datetime(
                load_df["datetime"], format='mixed').dt.hour#, infer_datetime_format=True
    
            load_df['month'] = pd.DatetimeIndex(
                load_df["datetime"]).month
            self.set_years_hours(self.years)
            peak_pivot = load_df.pivot_table(index=['year'], values=[
                self.load_forecast], aggfunc=np.max)
        else:
            load_df = self.load_data[self.index('load')]
            peak = max(load_df[self.load_forecast])
            peak_pivot = pd.DataFrame(index = self.years,columns = [self.load_forecast])
            self.set_years_hours(self.years)
            
            # Compound from the same anchor as load_par_adjust (load_base_year if set,
            # else years[0]) so PEAK matches the dispatched load_full. Previously the
            # first model year always used the raw (unscaled) peak, which under-stated
            # the PRM requirement in single-year runs with load_base_year < years[0].
            _anchor = self.load_base_year if self.load_base_year is not None else self.years[0]
            for y in self.years:
                peak_pivot.loc[y] = peak * (1 + self.load_growth) ** (y - _anchor)
            #for y in self.years:
             #   if y == self.years[0]:
              #      peak_pivot.loc[y] = peak
               # else:
                    #TODO: fix load growth
                    
                    #print(self.years)
                    #print(self.year_gap_array[y])
                #    peak_pivot.loc[y] = peak*(1+self.year_gap_array[self.years.index(y)]*self.load_growth) #(self).year_gap*self.load_growth/100)
           
        return peak_pivot

    def find_regional_peak(self):
        '''
        Determines the annual peak per region

        Returns
        -------
        regional_peak_pivot : Returns annual peak per region, columns = region ids

        ''' 
        load_df = self.load_data[self.index('load')]
        bus_df  = self.load_data[self.index('bus')]

        years_int   = [int(y) for y in self.years]
        regions_int = [int(r) for r in self.regional_load_growth.keys()]
        # system-wide shares (sum across all buses ~= 100)
        regional_share = (bus_df.groupby('Region')['Load_share'].sum().astype(float) / 100.0)

        years_in_file = set(int(y) for y in np.unique(load_df['year'].values))
        base_year     = int(load_df.loc[0, 'year'])

        # robust base peak: if base_year not in file, use overall max from file
        if base_year in years_in_file:
            base_peak = float(load_df.loc[load_df['year'] == base_year, self.load_forecast].max())
        else:
            base_peak = float(load_df[self.load_forecast].max())

        regional_peak_pivot = pd.DataFrame(index=years_int, columns=regions_int, dtype=float)
        for y in years_int:
            gap = y - base_year
            for r in regions_int:
                g = float((self.regional_load_growth or {}).get(r, 0.0))
                regional_peak_pivot.loc[y, r] = base_peak * float(regional_share.get(r, 0.0)) * ((1.0 + g) ** gap)
        return regional_peak_pivot

    def find_system_energy(self):
        '''
        Determines the annual system energy

        Returns
        -------
        energy_pivot : Returns annual system energy

        '''
        load_df = self.load_data[self.index('load')]
       
        years = np.unique(load_df['year'].values)
        if len(years) > 1:

            load_df["datetime"] = pd.to_datetime(
                load_df["datetime"], format='mixed')#, infer_datetime_format=True
            load_df["day"] = pd.to_datetime(
                load_df["day"], format='mixed').dt.date#, infer_datetime_format=True
            load_df["hour"] = pd.to_datetime(
                load_df["datetime"], format='mixed').dt.hour#, infer_datetime_format=True
    
            load_df['month'] = pd.DatetimeIndex(
                load_df["datetime"]).month
    
            energy_pivot = load_df.pivot_table(index=['year'], values=[
                self.load_forecast], aggfunc=np.sum)
        else:
            load_df = self.load_data[self.index('load')]
            energy = sum(load_df[self.load_forecast])
            energy_pivot = pd.DataFrame(index = self.years,columns = [self.load_forecast])
            # Same anchor as load_par_adjust / find_system_peak (see note there).
            _anchor = self.load_base_year if self.load_base_year is not None else self.years[0]
            for y in self.years:
                energy_pivot.loc[y] = energy * (1 + self.load_growth) ** (y - _anchor)
        return energy_pivot

    def find_regional_energy(self):
        '''
        Determines the annual energy per region

        Returns
        -------
        regional_energy_pivot : Returns annual energy per region, columns = region ids

        ''' 
        load_df = self.load_data[self.index('load')]
        bus_df  = self.load_data[self.index('bus')]

        years_int   = [int(y) for y in self.years]
        regions_int = [int(r) for r in self.regional_load_growth.keys()]
        regional_share = (bus_df.groupby('Region')['Load_share'].sum().astype(float) / 100.0)

        years_in_file = set(int(y) for y in np.unique(load_df['year'].values))
        base_year     = int(self.years[0])

        if base_year in years_in_file:
            base_energy = float(load_df.loc[load_df['year'] == base_year, self.load_forecast].sum())
        else:
            base_energy = float(load_df[self.load_forecast].sum())

        regional_energy_pivot = pd.DataFrame(index=years_int, columns=regions_int, dtype=float)
        for y in years_int:
            gap = y - base_year
            for r in regions_int:
                g = float((self.regional_load_growth or {}).get(r, 0.0))
                regional_energy_pivot.loc[y, r] = base_energy * float(regional_share.get(r, 0.0)) * ((1.0 + g) ** gap)
        return regional_energy_pivot

    def create_season_map(self):
        '''
        Creates season map

        Returns
        -------
        None.

        '''
        seasons = [1, 1, 2, 2, 2, 3, 3, 3, 4, 4, 4, 1]
        month_to_season = dict(zip(range(1, 13), seasons))
        df = pd.DataFrame(columns=self.years)
        if self.block_selection.lower() not in ('repr_weeks', 'repr_weeks_linked', 'repr_weeks_chrono_linked'):
            if self.block_selection.lower() == 'Full_year'.lower():
                df = self.dt_info[str(self.years[0])].dt.month.map(
                    month_to_season)
                
            elif self.block_selection.lower() == 'Seasonal_blocks'.lower():
                for c in df.columns:
                    season_array = np.concatenate([np.ones(
                        5)*1, np.ones(5)*2, np.ones(5)*3, np.ones(5)*4, np.ones(5)*5])
                    df[c] = season_array
            elif self.block_selection.lower() in ('repr_3days_season', 'repr_3days_season_linked'):
                for c in df.columns:
                    season_array = np.concatenate([
                        np.ones(3 * 24) * 1,
                        np.ones(3 * 24) * 2,
                        np.ones(3 * 24) * 3,
                        np.ones(3 * 24) * 4,
                        np.ones(24) * 5
                    ])
                    df[c] = season_array
            else:
                for c in self.dt_info.columns:
                    # print(c)
                    df[c] = self.dt_info[c].dt.month.map(
                        month_to_season)
                df = df.dropna(axis=1)
        
        else:
            # for Repr_Weeks only
            for c in df.columns:
                season_array = np.concatenate([np.ones(
                    168)*1, np.ones(168)*2, np.ones(168)*3, np.ones(168)*4, np.ones(168)*5])
                df[c] = season_array

        self.season_map = df
       

    def load_par_adjust(self):
        """

        Adjust the load parameter to be inputted into the pyomo models

        Parameters
        ----------
        df : input dataframe
        bus_frac : array of percenatages to distribute load
        block_selection: specify block selection

        Returns
        -------
        load_dict : dictionary containing input ready data

        """
        df = self.load_blocks
        bus_frac = list(
            self.load_data[self.index('bus')]['Load_share'].values)       
        years = self.years   
        df.columns = self.years
        time, year = np.shape(df)
        bus_num = np.size(bus_frac)
        bus_nums = list(
            self.load_data[self.index('bus')]['Bus_number'].values)
        
        if self.block_selection.lower() == 'Peak_day'.lower():
            time, year = np.shape(df)
            time_array = np.array(np.arange(0, 24))
            season_array = 1
            df1 = pd.DataFrame(data=df.unstack(level=0))

            df1['s'] = season_array
            df1 = df1.reset_index()
            df1.columns = ['y', 'i', 'total', 's']
            df1['i'] = np.concatenate([time_array]*year)
        if self.block_selection.lower() == 'Peak_Week_Season'.lower():
            # for Peak week only
            time, year = np.shape(df)
            time_array = np.concatenate(
                [np.array(np.arange(0, 168))]*4)
            season_array = self.season_map(
                self.dt_info).unstack(level=0)[years]
            season_array = season_array.values
            df1 = pd.DataFrame(data=df.unstack(level=0))

            df1['s'] = season_array
            df1 = df1.reset_index()
            df1.columns = ['y', 'i', 'total', 's']
            df1['i'] = time_array
        if self.block_selection.lower() == 'Seasonal_blocks'.lower():
            time, year = np.shape(df)
            time_array = np.concatenate(
                [np.array(np.arange(0, 5))]*5)
            season_array = np.concatenate([np.ones(
                5)*1, np.ones(5)*2, np.ones(5)*3, np.ones(5)*4, np.ones(5)*5])
            df1 = pd.DataFrame(data=df.unstack(level=0))

            df1['i'] = np.concatenate([time_array]*year)
            df1['s'] = np.concatenate([season_array]*year)

            df1 = df1.reset_index()
            df1.columns = ['y', 'drop', 'total', 'i', 's']
            df1 = df1.drop('drop', axis=1)
        if self.block_selection.lower() in ('repr_weeks', 'repr_weeks_linked', 'repr_weeks_chrono_linked'):
            # for Peak week only
            time, year = np.shape(df)
            time_array = np.concatenate(
                [np.array(np.arange(0, 168))]*5)
            season_array = np.concatenate([np.ones(
                168)*1, np.ones(168)*2, np.ones(168)*3, np.ones(168)*4, np.ones(168)*5])
            df1 = pd.DataFrame(data=df.unstack(level=0))

            df1['i'] = np.concatenate([time_array]*year)
            df1['s'] = np.concatenate([season_array]*year)

            df1 = df1.reset_index()
            df1.columns = ['y', 'drop', 'total', 'i', 's']
            df1 = df1.drop('drop', axis=1)
        if self.block_selection.lower() in ('repr_3days_season', 'repr_3days_season_linked'):
            time, year = np.shape(df)
            # indices inside a year: 72 hours per season * 4 + 24 peak = 312
            time_array = np.concatenate([
                np.arange(0, 3 * 24),
                np.arange(0, 3 * 24),
                np.arange(0, 3 * 24),
                np.arange(0, 3 * 24),
                np.arange(0, 24)
            ])
            season_array = np.concatenate([
                np.ones(3 * 24) * 1,
                np.ones(3 * 24) * 2,
                np.ones(3 * 24) * 3,
                np.ones(3 * 24) * 4,
                np.ones(24) * 5
            ])
            df1 = pd.DataFrame(data=df.unstack(level=0))
            df1['i'] = np.concatenate([time_array] * year)
            df1['s'] = np.concatenate([season_array] * year)
            df1 = df1.reset_index()
            df1.columns = ['y', 'drop', 'total', 'i', 's']
            df1 = df1.drop('drop', axis=1)
        if self.block_selection.lower() == 'Full_year'.lower() or self.block_selection.lower() == 'Full_year_MY'.lower():
            time, year = np.shape(df)
            time_array = np.array(np.arange(0, time))
            # .unstack(level=0)
            season_array = self.season_map
            df1 = pd.DataFrame(data=df.unstack(level=0))

            df1['i'] = np.concatenate([time_array]*year)
            
            if self.block_selection.lower() == 'Full_Year_MY'.lower():
                df1['s'] = np.concatenate(
                    [season_array[season_array.columns[0]]]*year)
            else:
                df1['s'] = np.concatenate(
                    [season_array]*year)
            df1 = df1.reset_index()
            df1.columns = ['y', 'drop', 'total', 'i', 's']
            df1 = df1.drop('drop', axis=1)

            # Find season start hour and end hour for ES constraints
            if self.block_selection.lower() == 'Full_Year_MY'.lower():
                season_time_array = pd.DataFrame(
                    [season_array[season_array.columns[0]].values, time_array], index=['s', 'i']).T
            else:
                season_time_array = pd.DataFrame(
                    [season_array.values, time_array], index=['s', 'i']).T
            
            # Find the first and last hour of each season
            season_time_array['s'] = season_time_array['s'].astype(int)
            season_time_array['i'] = season_time_array['i'].astype(int)
            
            season_changes = season_time_array['s'].ne(season_time_array['s'].shift())
            season_starts = season_time_array.index[season_changes].tolist()
            season_ends = (season_time_array.index[season_changes.shift(-1, fill_value=False)]).tolist()
            #if season_ends[-1] != season_time_array.index[-1]:
                #season_ends.append(season_time_array.index[-1])

            self.start_hr = season_starts
            self.end_hr = season_ends

            #find last hour of one season and first hour of next
            
            #fh = np.array(season_time_array.index[season_changes])  # first hour of each season neglect t=0
            fh = np.array(season_time_array.index[season_changes])[1:]  # first hour of each season, skip the first
            lh = np.array(season_time_array.index[season_changes.shift(-1, fill_value=False)])  # last hour of each season

            self.last_hr = lh
            self.first_hr = fh

            '''
            lh = []#last hour
            fh = []#first hour
            for i in np.unique(season_time_array['i']):
                
                if i != 0:
                    s = season_time_array['s'][i]
                    s_1 = season_time_array['s'][i-1]
                    if s != s_1:  # and i != 0:
                        lh = np.concatenate(
                            (lh, i-1), axis=None)
                        fh = np.concatenate(
                            (fh, i), axis=None)
            '''
            
                        
            

        df1 = df1.set_index(['y', 's', 'i'])
        
        for b in np.arange(0, len(bus_nums)):
            df1[bus_nums[b]] = df1['total'] * (bus_frac[b]/100)#float(df1['total'])
            
        df1 = df1.drop(['total'], axis=1)
        df_final = pd.DataFrame(data=df1.stack(level=-1))
        df_final = df_final.rename_axis(
            ['y', 's', 'i', 'b'], axis=0)
        df_final = df_final.reset_index()

        df_final['b'] = df_final['b'].astype(int)
        df_final['y'] = df_final['y'].astype(int)
        df_final['s'] = df_final['s'].astype(int)
        df_final['i'] = df_final['i'].astype(int)

        df_final = df_final.set_index(['b', 'y', 's', 'i'])
        # df_final.index = df_final.index.map(str)
        all_bus_load = df_final.to_dict()[0]

        

        return all_bus_load

    def load_par_adjust_regional(self):
        """
        Adjust the load parameter for Pyomo using regional blocks.
        Mirrors load_par_adjust, but for each region r:
        regional_block(y,s,i) -> split to buses in r by within-region Load_share.
        Returns
        -------
        load_dict : dict keyed by (b, y, s, i)
        """

        reg_blocks = self.regional_load_blocks

        # Bus info and within-region weights
        bus_df = self.load_data[self.index('bus')][['Bus_number', 'Region', 'Load_share']].copy()
        bus_df['Load_share'] = bus_df['Load_share'].astype(float)
        bus_df['region_total'] = bus_df.groupby('Region')['Load_share'].transform('sum')
        bus_df['w_in_region']  = bus_df['Load_share'] / bus_df['region_total']

        years = self.years
        load_dict = {}

        # helper to build df1 (y,s,i,total) like the system-wide version
        def _to_y_s_i_total(df):
            df = df.copy()
            df.columns = years
            time, year = np.shape(df)

            if self.block_selection.lower() == 'peak_day':
                time_array = np.arange(0, 24)
                season_array = 1
                df1 = pd.DataFrame(data=df.unstack(level=0))
                df1['s'] = season_array
                df1 = df1.reset_index()
                df1.columns = ['y', 'i', 'total', 's']
                df1['i'] = np.concatenate([time_array] * year)

            elif self.block_selection.lower() == 'peak_week_season':
                time_array = np.concatenate([np.arange(0, 168)] * 4)
                season_array = self.season_map(self.dt_info).unstack(level=0)[years].values
                df1 = pd.DataFrame(data=df.unstack(level=0))
                df1['s'] = season_array
                df1 = df1.reset_index()
                df1.columns = ['y', 'i', 'total', 's']
                df1['i'] = time_array

            elif self.block_selection.lower() == 'seasonal_blocks':
                time_array = np.concatenate([np.arange(0, 5)] * 5)
                season_array = np.concatenate([np.ones(5)*1, np.ones(5)*2, np.ones(5)*3, np.ones(5)*4, np.ones(5)*5])
                df1 = pd.DataFrame(data=df.unstack(level=0))
                df1['i'] = np.concatenate([time_array] * year)
                df1['s'] = np.concatenate([season_array] * year)
                df1 = df1.reset_index()
                df1.columns = ['y', 'drop', 'total', 'i', 's']
                df1 = df1.drop('drop', axis=1)

            elif self.block_selection.lower() == 'repr_weeks':
                time_array = np.concatenate([np.arange(0, 168)] * 5)
                season_array = np.concatenate([np.ones(168)*1, np.ones(168)*2, np.ones(168)*3, np.ones(168)*4, np.ones(168)*5])
                df1 = pd.DataFrame(data=df.unstack(level=0))
                df1['i'] = np.concatenate([time_array] * year)
                df1['s'] = np.concatenate([season_array] * year)
                df1 = df1.reset_index()
                df1.columns = ['y', 'drop', 'total', 'i', 's']
                df1 = df1.drop('drop', axis=1)

            elif self.block_selection.lower() in ('repr_3days_season', 'repr_3days_season_linked'):
                # rows per year = 3 days/season * 24 * 4 seasons + 24 peak = 312
                time_array = np.concatenate([
                    np.arange(0, 3 * 24),
                    np.arange(0, 3 * 24),
                    np.arange(0, 3 * 24),
                    np.arange(0, 3 * 24),
                    np.arange(0, 24)
                ])
                season_array = np.concatenate([
                    np.ones(3 * 24) * 1,
                    np.ones(3 * 24) * 2,
                    np.ones(3 * 24) * 3,
                    np.ones(3 * 24) * 4,
                    np.ones(24) * 5
                ])
                df1 = pd.DataFrame(data=df.unstack(level=0))
                df1['i'] = np.concatenate([time_array] * year)
                df1['s'] = np.concatenate([season_array] * year)
                df1 = df1.reset_index()
                df1.columns = ['y', 'drop', 'total', 'i', 's']
                df1 = df1.drop('drop', axis=1)

            elif self.block_selection.lower() == 'full_year' or self.block_selection.lower() == 'full_year_my':
                time_array = np.arange(0, time)
                season_array = self.season_map
                df1 = pd.DataFrame(data=df.unstack(level=0))
                df1['i'] = np.concatenate([time_array] * year)
                if self.block_selection.lower() == 'full_year_my':
                    df1['s'] = np.concatenate([season_array[season_array.columns[0]]] * year)
                else:
                    df1['s'] = np.concatenate([season_array] * year)
                df1 = df1.reset_index()
                df1.columns = ['y', 'drop', 'total', 'i', 's']
                df1 = df1.drop('drop', axis=1)

            else:
                raise Exception("Invalid selection")

            return df1.set_index(['y', 's', 'i'])

        # Build (b,y,s,i) dict by region, then buses within that region
        for r, df_reg in reg_blocks.items():
            # df_reg: regional block (rows=time-steps, cols=str(year))
            df1 = _to_y_s_i_total(df_reg)  # index (y,s,i), column 'total'
            # buses in this region
            buses_r = bus_df.loc[bus_df['Region'] == r, ['Bus_number', 'w_in_region']]
            for _, row in buses_r.iterrows():
                bnum = int(row['Bus_number'])
                w    = float(row['w_in_region']) 
                df1[bnum] = df1['total'] * w

            # stack to dict and merge
            df1 = df1.drop(columns=['total'])
            df_final = pd.DataFrame(data=df1.stack(level=-1))
            df_final = df_final.rename_axis(['y', 's', 'i', 'b'], axis=0).reset_index()
            df_final = df_final.set_index(['b', 'y', 's', 'i'])
            load_dict_r = df_final.to_dict()[0]
            # merge into overall dict
            load_dict.update(load_dict_r)

        return load_dict

    def ren_profile_par_adj(self, tech_type):
        '''
        Renewable profile adjustment for model input
        
        Parameters
        ----------
        tech_type : Technology type
        
        Returns
        -------
        ren_df_all_years : dictionary for model input
        
        '''
        if tech_type == 'upv_ex':
            index = 'solar'
            bus_nums = self.bus_upv_ex_num
        elif tech_type == 'upv_can':
            index = 'solar_cand'
            bus_nums = self.bus_solar_can_num
        elif tech_type == 'wind_ex':
            index = 'wind'
            bus_nums = self.bus_wind_ex_num
        elif tech_type == 'wind_can':
            index = 'wind_cand'
            bus_nums = self.bus_wind_can_num
        elif tech_type == 'hydro_ex':
            index = 'hydro'
            bus_nums = self.bus_hydro_ex_num
        else:
            logging.error(
                "Invalid renewable generator type: {error}".format(tech_type))
            
        ren_df = self.load_data[self.index(index)]
        
        tech_nums = self.tech_nums[tech_type]
        if tech_type == 'hydro_ex':
            # Profile columns are matched to generators by position (as for
            # solar/wind), so require hydro.csv columns == Hydro Gen_nums in
            # gen.csv order.
            _cols = [str(c) for c in ren_df.columns[3:3 + len(tech_nums)]]
            _expected = [str(int(_g)) for _g in tech_nums]
            if _cols != _expected:
                raise ValueError(
                    f'hydro.csv columns {_cols} do not match Hydro Gen_nums {_expected} '
                    '(gen.csv order). Rebuild with build_hydro_profile.py.')
        block_selection = self.block_selection
        years = self.years  
        ren_df['datetime'] = pd.to_datetime(ren_df['datetime'], format='mixed')#, infer_datetime_format=True
        ren_df['day'] = ren_df['datetime'].dt.strftime('%m-%d')
        #ren_df['day'] = pd.to_datetime(ren_df['datetime'], format='%m-%d', infer_datetime_format=False)#.strftime('%Y-%m-%d')
        
        
        
        if block_selection.lower() == 'Peak_Week_Season'.lower():
        
            date_selected = self.dt_info[str(
                years[0])].values
            if years[0] != ren_df['datetime'][0].year:
                ren_df['datetime'].year = years[0]
        
            ren_df_selected = ren_df[ren_df['datetime'].isin(
                date_selected)].drop(['datetime', 'year', 'day'], axis=1)
            # for Peak week only
            time, year = np.shape(ren_df_selected)
            time_array = np.concatenate(
                [np.array(np.arange(0, time/4))]*4)
            season_array = self.season_map[str(
                years[0])].values
        elif block_selection.lower() in ('repr_weeks', 'repr_weeks_linked'):
            time_array = np.concatenate(
                [np.array(np.arange(0, 168))]*5)
            season_array = np.concatenate([np.ones(
                168)*1, np.ones(168)*2, np.ones(168)*3, np.ones(168)*4, np.ones(168)*5])
            seasons = [1, 1, 2, 2, 2, 3, 3, 3, 4, 4, 4, 1]
            month_to_season = dict(
                zip(range(1, 13), seasons))
            ren_df['month'] = pd.DatetimeIndex(
                ren_df['datetime']).month
            ren_df['hour'] = pd.DatetimeIndex(
                ren_df['datetime']).hour
            ren_df['s'] = ren_df['month'].map(
                month_to_season)
        
            ren_df['day_of_week'] = ren_df['datetime'].apply(
                date.isoweekday)
            ren_df_pivot = ren_df.pivot_table(
                index=['day_of_week', 'hour', 's'], values=ren_df.columns[3:3+len(tech_nums)], aggfunc='mean')
            ren_df_pivot = ren_df_pivot.reset_index()
            _peak_dates = getattr(self, 'repr_weeks_peak_dates', None)
            if _peak_dates:
                # Peak week (s = 5): actual hourly profiles on the same 7 dates
                # as the peak-week load block, in chronological order.  Columns
                # are reordered to the pivot's column order so the positional
                # column -> (bus, gen) mapping below is identical for all s.
                _tech_cols = [c for c in ren_df_pivot.columns
                              if c not in ('day_of_week', 'hour', 's')]
                _peak = ren_df.loc[ren_df['datetime'].dt.date.isin(_peak_dates)]
                _peak = _peak.sort_values('datetime')[_tech_cols].reset_index(drop=True)
                if len(_peak) != 168:
                    raise ValueError(f"Repr_Weeks peak week has {len(_peak)} renewable "
                                     f"profile hours ({index}.csv); expected 168.")
                _peak['day_of_week'] = 0
                _peak['hour'] = 0
                _peak['s'] = 5
                _peak = _peak[list(ren_df_pivot.columns)]
            else:
                # Legacy fallback: average summer week.
                _peak = ren_df_pivot.loc[ren_df_pivot['s'] == 3]
            ren_df_selected = pd.concat([ren_df_pivot.loc[ren_df_pivot['s'] == 1],
                                           ren_df_pivot.loc[ren_df_pivot['s'] == 2],
                                           ren_df_pivot.loc[ren_df_pivot['s'] == 3],
                                           ren_df_pivot.loc[ren_df_pivot['s'] == 4],
                                           _peak])
            ren_df_selected['y'] = years[0]
            ren_df_selected = ren_df_selected.drop(
                ['day_of_week', 'hour'], axis=1)

        elif block_selection.lower() == 'repr_weeks_chrono_linked':
            # Actual hourly profiles on the same dates as the load blocks
            # (construct_load_blocks: repr_weeks_chrono_dates, s = 1..5), in
            # chronological order; the hours must equal the load hours exactly.
            _dates = self.repr_weeks_chrono_dates
            if not _dates or self.repr_weeks_chrono_dt is None:
                raise ValueError('Repr_Weeks_Chrono_Linked: construct_load_blocks must run before ren_profile_par_adj')
            _r = ren_df.copy()
            _r['_date'] = _r['datetime'].dt.date
            _parts = []
            for _s in range(1, 6):
                _p = _r.loc[_r['_date'].isin(_dates[_s])].sort_values('datetime')
                if len(_p) != 168:
                    raise ValueError(f'Repr_Weeks_Chrono_Linked block {_s} has {len(_p)} renewable '
                                     f'profile hours ({index}.csv); expected 168.')
                _parts.append(_p)
            ren_df_selected = pd.concat(_parts, ignore_index=True)
            if list(pd.DatetimeIndex(ren_df_selected['datetime'])) != list(self.repr_weeks_chrono_dt):
                raise ValueError(f'Repr_Weeks_Chrono_Linked: {index}.csv hours do not match the load hours')
            ren_df_selected = ren_df_selected.drop(['datetime', 'year', 'day', '_date'], axis=1, errors='ignore')
            time_array = np.concatenate([np.arange(0, 168)] * 5)
            season_array = np.concatenate([np.ones(168) * _s for _s in range(1, 6)])

        elif block_selection.lower() in ('repr_3days_season', 'repr_3days_season_linked'):
            # 3 representative days (72 hrs) per season for 4 seasons + 1 peak day (24 hrs) = 312 hrs
            # Extract date and hour
            ren_df['date'] = ren_df['datetime'].dt.date
            ren_df['hour'] = pd.DatetimeIndex(ren_df['datetime']).hour

            # Map months to seasons
            seasons_map = [1, 1, 2, 2, 2, 3, 3, 3, 4, 4, 4, 1]
            month_to_season = dict(zip(range(1, 13), seasons_map))
            ren_df['s'] = ren_df['datetime'].dt.month.map(month_to_season)

            rep_days_list = []
            avg_days = pd.DataFrame()
            # Select 3 representative days per season
            for s in [1, 2, 3, 4]:
                season_data = ren_df[ren_df['s'] == s]

                # Pivot to day × hour × tech
                pivot = season_data.pivot_table(
                    index=['date','hour','s'],
                    values=season_data.columns[3:3+len(tech_nums)],
                    aggfunc='mean'
                ).reset_index()

                # Split unique days into 3 chunks
                unique_days = pivot['date'].unique()
                day_chunks = np.array_split(unique_days, 3)

                avg_days1 = []
                for c, days in enumerate(day_chunks, start=1):
                    avg_day = (pivot[pivot['date'].isin(days)]
                            .groupby('hour')[pivot.columns[2:]].mean()
                            .reset_index())
                    avg_day = avg_day.drop('hour', axis=1)
                    avg_day['s'] = s
                    # avg_day['rep_day'] = c  # mark which of the 3 it is
                    #
                    avg_days1.append(avg_day)
                    
                avg_days = pd.concat(avg_days1, ignore_index=True)
                avg_days['i'] = np.arange(0, 72)
                avg_days = avg_days.set_index(['s','i'])
                #print('Average days')
                #print(avg_days)
                
                rep_days_list.append(avg_days)
                
            rep_days_df = pd.concat(rep_days_list, ignore_index=False)
            #print(rep_days_df)
            
            # Average day in July for peak
            july_data = ren_df[ren_df['datetime'].dt.month == 7]
            july_pivot = july_data.pivot_table(
                #index='date',
                index=['hour'],
                values=july_data.columns[3:3+len(tech_nums)],
                aggfunc='mean'
            )
            #print(july_pivot)
            #avg_july_day = july_pivot.mean(axis=0).to_frame().T.reset_index(drop=True)
            july_pivot['s'] = 5   
            july_pivot['i'] = np.arange(0, 24)
            july_pivot = july_pivot.set_index(['s','i'])
            # Combine with representative days
            ren_df_selected = pd.concat([rep_days_df, july_pivot], ignore_index=True)
            #print(ren_df_selected)
            # Create time and season arrays
            time_array = np.concatenate([np.arange(0, 72)]*4 + [np.arange(0, 24)])
            season_array = np.concatenate([np.ones(72)*1, np.ones(72)*2, np.ones(72)*3, np.ones(72)*4, np.ones(24)*5])

            # Assign arrays and year
            ren_df_selected['i'] = time_array
            ren_df_selected['s'] = season_array
            ren_df_selected['y'] = years[0]

            # Keep only columns in the format matching Repr_Weeks
            #ren_df_selected = ren_df_selected[ren_df_selected.columns[3:3+len(tech_nums)].tolist()]# + ['y','s','i']]
            
            #print(ren_df_selected)
            #ren_df_selected = ren_df_selected.drop(
                #['hour'], axis=1)
            

        elif self.block_selection.lower() == 'Seasonal_blocks'.lower():
            '''
            
            Develop seasonal blocks..
            
            for each season --> partition into 
                12AM-6AM
                6AM-10AM
                10AM-2PM
                2PM-6PM
                6PM-12AM
            then add one peak block...
                12AM-6AM
                6AM-10AM
                10AM-2PM
                2PM-6PM
                6PM-12AM 
            TOTAL: 25 operating conditions/year
            
            '''
            time_array = np.concatenate(
                [np.array(np.arange(0, 5))]*5)
            season_array = np.concatenate([np.ones(
                5)*1, np.ones(5)*2, np.ones(5)*3, np.ones(5)*4, np.ones(5)*5])
        
            seasons = [1, 1, 2, 2, 2,
                       3, 3, 3, 4, 4, 4, 1]
            month_to_season = dict(
                zip(range(1, 13), seasons))                 
            
            hours_b = [1,1,1,1,1,1,1,2,2,2,2,3,3,3,3,4,4,4,4,5,5,5,5,5]
            hour_to_block = dict(
                zip(range(0,24), hours_b))
            ren_df['month'] = pd.DatetimeIndex(
                ren_df['datetime']).month
            ren_df['hour'] = pd.DatetimeIndex(
                ren_df['datetime']).hour
            ren_df['s'] = ren_df['month'].map(
                month_to_season)
            ren_df['block'] = ren_df['hour'].map(
                hour_to_block)
        
            ren_df['day_of_week'] = ren_df['datetime'].apply(
                date.isoweekday)
            ren_df_pivot = ren_df.pivot_table(
                index=['block', 's'], values=ren_df.columns[3:3+len(tech_nums)], aggfunc='mean')
            ren_df_pivot = ren_df_pivot.reset_index()
            ren_df_selected = pd.concat([ren_df_pivot.loc[ren_df_pivot['s'] == 1],
                                           ren_df_pivot.loc[ren_df_pivot['s'] == 2],
                                           ren_df_pivot.loc[ren_df_pivot['s'] == 3],
                                           ren_df_pivot.loc[ren_df_pivot['s'] == 4],
                                           ren_df_pivot.loc[ren_df_pivot['s'] == 3]])
            ren_df_selected['y'] = years[0]
            ren_df_selected = ren_df_selected.drop(
                ['block'], axis=1)
            
            
        elif block_selection.lower() == 'Full_Year'.lower() or self.block_selection.lower() == 'Full_year_MY'.lower():
        
            season_array = self.season_map
            if self.block_selection.lower() == 'Full_Year_MY'.lower():
                season_array = season_array[season_array.columns[0]].values
            else:
                season_array = season_array.values
        
            date_selected = self.dt_info[str(
                years[0])].values
            
            #Handle leap day if leap year is selected AND leap day is in the load data
            dates = pd.to_datetime(self.dt_info[str(years[0])].values)
            has_leap_day = any((d.month == 2 and d.day == 29) for d in dates)

            if calendar.isleap(self.years[0]) and has_leap_day:
                # Find the row for February 28th
                #print('yes')
                feb_28_row = ren_df[ren_df['day'] == "02-28"]
                #print(feb_28_row)
                if not feb_28_row.empty:
                    # Create a new row for February 29th with the same renewable profile as February 28th -quick fix for now
                    feb_29_row = feb_28_row.copy()
                    feb_29_row['day'] = "02-29"
                    
                    # Append the new row to the DataFrame
                    ren_df = pd.concat([ren_df, feb_29_row], ignore_index=True)
                    
            ren_df_selected = ren_df.drop(
                ['datetime', 'year', 'day'], axis=1)
            
            time, year = np.shape(ren_df_selected)
            time_array = np.array(np.arange(0, time))
        elif self.block_selection.lower() == 'Peak_day'.lower():
            '''Only used for testing'''
            date_selected = self.dt_info[str(
                years[0])].values
            date_selected = pd.to_datetime(date_selected).strftime('%m-%d')
            #print(ren_df['day'])
            #print(date_selected)
            
            if years[0] != ren_df['datetime'][0].year:
                ren_df['datetime'].year = years[0]
            
            ren_df_selected = ren_df[ren_df['day'].isin(
                date_selected)].drop(['datetime', 'year', 'day'], axis=1)
            time, year = np.shape(ren_df_selected)
            time_array = np.array(np.arange(0, time))
            season_array=1
            #print(ren_df_selected)
            
        
        ren_df_selected['i'] = time_array
    
        ren_df_selected['s'] = season_array

        ren_df_selected['y'] = years[0]
        
        ren_df_selected = ren_df_selected.set_index(
            ['y', 's', 'i'])

        # Select profile columns by Gen_num label, in tech_nums order, before
        # the positional (bus, gen) assignment below.  pivot_table / groupby
        # (Repr_Weeks, Repr_3Days, Seasonal_blocks) sort columns as strings,
        # e.g. '100' < '70', which previously gave each unit another unit's
        # profile when a file's Gen_nums were not in string order
        # (solar_cand.csv: all 73 Solar_Cand columns).  Label selection also
        # stays correct if units are removed from gen.csv (prune_inactive_units).
        _gen_cols = [str(int(_g)) for _g in tech_nums]
        ren_df_selected.columns = [str(c) for c in ren_df_selected.columns]
        _missing = [c for c in _gen_cols if c not in ren_df_selected.columns]
        if _missing:
            raise ValueError(f'{index}.csv has no profile column for Gen_num(s) {_missing}')
        ren_df_selected = ren_df_selected[_gen_cols]

        bus_gen_num = tuple(zip(bus_nums, tech_nums))
        ren_df_selected.columns = pd.MultiIndex.from_tuples(
            bus_gen_num)
        
        ren_df_selected_us = ren_df_selected.unstack(
            level=['y', 's', 'i']).to_frame()
        ren_df_selected_us = ren_df_selected_us.rename_axis(
            ['b', 'g', 'y', 's', 'i'], axis=0)
        ren_df_selected_us = ren_df_selected_us.rename_axis(
            ['value'], axis=1)
        
        # now repeat for each year
        for y in years:
            if y == years[0]:
                ren_df_all_years = ren_df_selected_us
            else:
                new_y_df = ren_df_selected_us.reset_index(
                    ['b', 'g', 'y', 's', 'i'])
                new_y_df['y'] = y
                new_y_df = new_y_df.set_index(
                    ['b', 'g', 'y', 's', 'i'])
        
                ren_df_all_years = pd.concat(
                    [ren_df_all_years, new_y_df])
        
        ren_df_all_years.index = pd.MultiIndex.from_frame(
            pd.DataFrame(index=ren_df_all_years.index)
            .reset_index(['b', 'g', 'y', 's', 'i']).astype(int))
        
        ren_df_all_years = ren_df_all_years.dropna()
        
        ren_df_all_years = ren_df_all_years.to_dict()[0]
        
        ren_df_all_years = self.round_params(ren_df_all_years)
        #print(ren_df_all_years)
        
        return ren_df_all_years
            
    def capex_par_adjust(self):
        '''
        For non-energy storage technologies, adjust capex data.

        Returns
        -------
        capex_df_dict : Dictionary of capex data with correct indices
        '''
        capex_t_df = self.load_data[self.index('capex_tech')]
        years = self.years
        bus_tech_nums = self.load_data[self.index('gen')][[
            'Bus_num', 'Gen_num', 'Gen_name', 'Tech_Num']]

        # Vectorized replacement for the old per-generator for-loop.
        # Old: O(G × T) — iterated every generator with iloc[g] and filtered
        # capex_t_df by Tech_num on each iteration.
        # New: filter candidate non-ES generators once, then merge on Tech_Num.
        non_es_cand_mask = (
            bus_tech_nums['Gen_num'].isin(self.tech_nums['candidates']) &
            ~bus_tech_nums['Gen_num'].isin(self.tech_nums['storage'])
        )
        filtered_gens = bus_tech_nums.loc[non_es_cand_mask, ['Gen_num', 'Tech_Num']]

        capex_data = capex_t_df.drop(['Tech_name'], axis=1)
        merged = filtered_gens.merge(
            capex_data, left_on='Tech_Num', right_on='Tech_num'
        ).drop(['Tech_Num', 'Tech_num'], axis=1).set_index('Gen_num')

        capex_df = merged

        capex_df.columns = capex_df.columns.astype(int)
        capex_df_us = capex_df.unstack(level=0).rename_axis(
            ['y', 'g'], axis=0).reset_index(['g', 'y']).set_index(['g', 'y'])

        # filter out years not used
        capex_df_us = capex_df_us[capex_df_us.index.isin(
            list(years), level=1)]
        capex_df_dict = capex_df_us.to_dict()[0]
        return capex_df_dict

    def capex_es_pwr_par_adjust(self):
        '''
        For energy storage technologies power rating cost

        Returns
        -------
        capex_es_pwr_df_dict : Dictionary of capex data with correct indices

        '''

        if self.es_cost in ('Base', 'Mid'):
            capex_es_df = self.load_data[self.index('capex_es')]
        elif self.es_cost == 'Low':
            capex_es_df = self.load_data[self.index('capex_l_es')]
        elif self.es_cost == 'High':
            capex_es_df = self.load_data[self.index('capex_h_es')]
        else:
            raise ValueError(f"Invalid es_cost value '{self.es_cost}'. "
                             f"Accepted values: 'Base', 'Mid', 'Low', 'High'.")
            
        capex_es_df = capex_es_df[capex_es_df['Cost'] == 'Power']
        capex_es_df = capex_es_df.drop(['Cost'], axis=1)
        # Constant power CAPEX override for named techs (all year columns); change (z).
        capex_es_df = self._apply_storage_capex_override(capex_es_df, 'Power')
        years = self.years
        bus_tech_nums = self.load_data[self.index('gen')][[
            'Bus_num', 'Gen_num', 'Gen_name', 'Tech_Num']]

        # Vectorized replacement for the old per-generator for-loop.
        es_cand_mask = (
            bus_tech_nums['Gen_num'].isin(self.tech_nums['storage']) &
            bus_tech_nums['Gen_num'].isin(self.tech_nums['candidates'])
        )
        filtered_gens = bus_tech_nums.loc[es_cand_mask, ['Gen_num', 'Tech_Num']]

        capex_data = capex_es_df.drop(['Tech_name'], axis=1)
        merged = filtered_gens.merge(
            capex_data, left_on='Tech_Num', right_on='Tech_num'
        ).drop(['Tech_Num', 'Tech_num'], axis=1).set_index('Gen_num')

        capex_df = merged

        capex_df.columns = capex_df.columns.astype(int)
        capex_df_us = capex_df.unstack(level=0).rename_axis(
            ['y', 'g'], axis=0).reset_index(['g', 'y']).set_index(['g', 'y'])

        capex_df_us = capex_df_us[capex_df_us.index.isin(
            list(years), level=1)]
        capex_es_pwr_df_dict = capex_df_us.to_dict()[0]
        return capex_es_pwr_df_dict

    def capex_es_energy_par_adjust(self):
        '''
        For energy storage technologies energy rating cost

        Returns
        -------
        capex_es_energy_df_dict : Dictionary of capex data with correct indices

        '''
        if self.es_cost in ('Base', 'Mid'):
            capex_es_df = self.load_data[self.index('capex_es')]
        elif self.es_cost == 'Low':
            capex_es_df = self.load_data[self.index('capex_l_es')]
        elif self.es_cost == 'High':
            capex_es_df = self.load_data[self.index('capex_h_es')]
        else:
            raise ValueError(f"Invalid es_cost value '{self.es_cost}'. "
                             f"Accepted values: 'Base', 'Mid', 'Low', 'High'.")
        capex_es_df = capex_es_df[capex_es_df['Cost'] == 'Energy']
        capex_es_df = capex_es_df.drop(['Cost'], axis=1)
        # Constant energy CAPEX override for named techs (all year columns); change (y).
        capex_es_df = self._apply_storage_capex_override(capex_es_df, 'Energy')
        years = self.years
        bus_tech_nums = self.load_data[self.index('gen')][[
            'Bus_num', 'Gen_num', 'Gen_name', 'Tech_Num']]

        # Vectorized replacement for the old per-generator for-loop.
        es_cand_mask = (
            bus_tech_nums['Gen_num'].isin(self.tech_nums['storage']) &
            bus_tech_nums['Gen_num'].isin(self.tech_nums['candidates'])
        )
        filtered_gens = bus_tech_nums.loc[es_cand_mask, ['Gen_num', 'Tech_Num']]

        capex_data = capex_es_df.drop(['Tech_name'], axis=1)
        merged = filtered_gens.merge(
            capex_data, left_on='Tech_Num', right_on='Tech_num'
        ).drop(['Tech_Num', 'Tech_num'], axis=1).set_index('Gen_num')

        capex_df = merged

        capex_df.columns = capex_df.columns.astype(int)
        capex_df_us = capex_df.unstack(level=0).rename_axis(
            ['y', 'g'], axis=0).reset_index(['g', 'y']).set_index(['g', 'y'])
        capex_df_us = capex_df_us[capex_df_us.index.isin(
            list(years), level=1)]
        capex_es_energy_df_dict = capex_df_us.to_dict()[0]
        return capex_es_energy_df_dict

    def fp_par_adjust(self):
        '''
        Adjust fuel price data for model input

        Returns
        -------
        fuel_df_dict : Dictionary of fuel price data

        '''
        fuel_df = self.load_data[self.index('fuel')]
        years = self.years
        fuel_df = fuel_df.set_index('Gen_num').drop(['Gen_name', 'Bus', 'Tech'], axis=1)
        fuel_df.columns = fuel_df.columns.astype(int)
        fuel_df_us = fuel_df.unstack(level=0).rename_axis(
            ['y', 'g'], axis=0).reset_index(['g', 'y']).set_index(['g', 'y'])
        fuel_df_us = fuel_df_us[fuel_df_us.index.isin(
            list(years), level=1)]
        fuel_df_dict = fuel_df_us.to_dict()[0]
        #fuel_df_dict = self.round_params(fuel_df_dict)
        return fuel_df_dict


