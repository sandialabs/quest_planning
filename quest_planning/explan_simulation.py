# -*- coding: utf-8 -*-
"""
Created on Fri Jul 12 11:06:12 2024

@author: cjnewlu
"""
import os.path
import yaml
import argparse
import logging
from quest_planning.explan.explan_data_handler import ExplanDataHandler
from quest_planning.explan.explan_optimizer import ExplanOptimizer
from quest_planning.explan.explan_results_viewer import ExplanResultsViewer
from quest_planning.progress.run_progress import ProGRESS_Exporter
from quest_planning.pcm.run_pcm import PCM_Exporter

class Explan:
    def __init__(self, config):
        '''
        Initialize Explan class with configuration dictionary

        Parameters
        ----------
        config : dict
            Configuration dictionary containing all necessary parameters.
        '''
        self.config = config
        #Define data handler
        self.data_handler = ExplanDataHandler()
        # Define Optimizer
        self.optimizer = None
        # Define results viewer
        self.results = None

    def setup_data_handler(self):
        ''' Initiate and setup data_handler'''
        # Define the data_handler
        d = self.data_handler
        # set the config file
        config = self.config

        # Assign the configuration options to the data_handler
        d.set_data_ls_index(config['data_ls'])
        d.data_dir = config['data_dir']
        
        #Time Horizon and scenario configuration
        d.set_start_year(config['start_year'])
        d.set_end_year(config['end_year'])
        #d.set_year_gap(config['year_gap'])
        d.set_scenario(config['scenario'])
        d.set_tx_model(config['tx_model'])
        d.set_transmission_expansion(config['trans_expansion'])
        d.set_years_hours(config['years'])
        d.set_block_selection(config['block_selection'])
        d.set_repr_weeks_chrono(config.get('repr_weeks_chrono'))
        d.set_es_cost(config['es_cost'])
        d.set_ldes_switch(config['ldes_switch'])
        d.set_load_profile(config['load_forecast'])

        #To include regional load growth
        if config.get('regional_load_growth_option', False):
            # Regional growth
            d.set_load_growth(
                load_growth_value=config.get('load_growth', 0),
                regional_load_growth_option=True,
                regional_growth_list=config.get('regional_load_growth', [])
            )
            if not config.get('regional_prm', False):
                raise ValueError("For regional load growth, regional PRM values must be used. Set `regional_prm` to True and populate `prm.csv` file.")
        else:
            # System-wide growth
            d.set_load_growth(
                load_growth_value=config.get('load_growth', 0),
                regional_load_growth_option=False
            )

        # Anchor year for load growth compounding: (1 + rate)^(y - load_base_year).
        # Defaults to None; set_load_base_year() will fall back to self.years[0] when None.
        d.set_load_base_year(config.get('load_base_year', None))

        #To include time varying capacity credits
        if config.get('time_varying_capacity_credit', False):
            d.set_capacity_credits(config.get('time_varying_capacity_credit'))

        # Economic parameters
        d.set_discount_rate(config['discount_rate'])
        d.set_base_currency_year(config['base_curr_year'])
        d.set_end_effects(config['end_effects'])
        d.set_voll(config['voll'])
        d.set_tax_credit_end_year(config['tax_credit_end_year'])
            
        #Modeling options
        d.set_reserves_option(config['reserves_option'])
        d.set_tax_credits_option(config['tax_credits_option'])
        d.set_es_lifetime_cost_option(config['es_lifetime_cost_option'])
        d.set_large_load_option(config.get('large_load_option', False))
        d.set_solver(config['solver'])
        d.set_system_name(config['system'])
        d.set_mva_base(config['mva_base'])
        # Optional DC power flow settings (used only when tx_model == 'dc'); absent = previous defaults
        # (slack bus 113, line angle-difference limit 30 deg, bus angle bound 60 deg).
        d.set_dc_power_flow_options(slack_bus=config.get('slack_bus', None),
                                    angle_diff_limit_deg=config.get('dc_angle_diff_limit_deg', None),
                                    bus_angle_limit_deg=config.get('dc_bus_angle_limit_deg', None))
        
        #System-wide resource limits
        d.set_system_wide_wind_max(config['system_wide_wind_max'])
        d.set_system_wide_solar_max(config['system_wide_solar_max'])
        d.set_system_wide_tx_expansion_max(config['system_wide_tx_expansion_max'])
        d.set_system_wide_gas_max(config['system_wide_gas_max'])
        
        #set reserve parameters
        d.set_reserve_params(config['prm'],config['reg_res_req'],config['spin_res_req'],config['flex_res_req'])
        d.set_prm(config['prm'], regional_load_growth_option=config.get('regional_load_growth_option', False))
        # PRM on/off switch; optional key, defaults to True (previous behaviour: cPRM always registered).
        d.set_prm_option(config.get('prm_option', True))
        
        #ES min and max SOC %
        # terminal_level is optional; defaults to ini_level when absent (backward-compatible).
        d.set_es_soc_min_max(config['soc_min'], config['soc_max'], config['ini_level'],
                             terminal_level=config.get('terminal_level', None))
        
        #Custom retirement schedule
        d.set_custom_retirement_years(config['custom_retirement'],
                                      config['ng_retirement_year'],
                                      config['coal_retirement_year'],
                                      config['nuclear_retirement_year'],
                                      config['oil_retirement_year'])
        # Optional per-technology retirement-year override, e.g. {Coal: 2050, Gas_CT: 2045}.
        # Rewrites gen.csv RetYr at load time; absent = gen.csv retirements unchanged.
        d.set_retirement_year_override(config.get('retirement_year_override', None))
        #RPS policy flag
        d.set_rps_policy(config['rps_policy'])
        #Co2 policy flag
        d.set_co2_policy(config['co2_policy'])
        d.set_co2_intensity_policy(config['co2_intensity_policy'])
        
        d.set_es_lifetime_extension(config['es_lifetime_extension'])

        d.set_resource_bus_limits(config['limit_by_buses'])

        # RTE study: optional system-wide storage investment floor.
        # Key is absent from existing configs, so defaults to None (constraint disabled).
        d.set_storage_min_invest(config.get('storage_min_invest', None))

        # RTE study: optional system-wide storage investment ceiling.
        # Key is absent from existing configs, so defaults to None (constraint disabled).
        d.set_storage_max_invest(config.get('storage_max_invest', None))

        # Optional: drop units fixed at zero capacity (Cap = 0 and no allowed
        # investment) to shrink the model.  Absent = False (full unit list).
        d.set_prune_inactive_units(config.get('prune_inactive_units', False))

        # E3 RTE sweep: optional per-technology RTE override.
        # Key is absent from all non-E3 configs; defaults to None (no override).
        d.set_rte_override(config.get('rte_override', None))

        # Experiment 1b: optional per-technology storage energy CAPEX override ($/kWh).
        # Key is absent from all other configs; defaults to None (capex_es.csv as-is).
        d.set_storage_capex_override(config.get('storage_capex_override', None))

        # HPC: configurable solver thread count (matches SLURM --cpus-per-task).
        # Defaults to 8 when not specified so existing configs are unaffected.
        d.solver_threads = config.get('solver_threads', 8)

        # Optional Gurobi parameters (e.g. {Method: 2, BarConvTol: 1.0e-6, Crossover: 0}).
        # Override the defaults in Optimizer.run() (optimizer.py); absent = defaults only.
        d.solver_options = dict(config.get('solver_options') or {})

        # Large load configuration
        if config.get('large_load_option', False):
            d.read_large_loads_config(config)

    def load_data(self):
        self.data_handler.get_data()
    
    # To include regional load blocks
    def construct_load_blocks(self):
        if self.config.get('regional_load_growth_option', False):
            self.data_handler.construct_regional_load_blocks()
        else:
            self.data_handler.construct_load_blocks()

    def process_large_loads(self):
        '''Process large load data into optimizer-ready format'''
        if self.config.get('large_load_option', False):
            self.data_handler.process_large_loads()

    def run_optimizer(self):
        ''' Run the optimization model'''
        self.optimizer = ExplanOptimizer(
            self.data_handler, solver=self.config['solver'])
        self.var_dict, self.par_dict, self.timestamp = self.optimizer.run()

    def view_results(self):
        ''' Process and visualize results'''
        self.results = ExplanResultsViewer(self.data_handler)
        self.results.stacked_bar_by_bus_option = self.config['stacked_bar_by_bus']
        self.results.policy_plot_option = self.config['policy_plot_option']
        self.results.generate_plots = self.config.get('generate_plots', True)
        self.results.process_results(
            self.var_dict, self.par_dict, self.timestamp, self.optimizer.report,
            results_dir=self.config.get('results_dir', None)
        )

    def run_post_process(self):
        if self.config.get("build_reliability_model", False):
            prg = ProGRESS_Exporter(self)
            prg.export_data(self.config["rel_evaluation_years"])
            if self.config.get("run_reliability_assessment", False):
                prg.run_ProgRESS_simulation(prg.main_path, self.config["rel_evaluation_years"])

        if self.config.get("build_pcm_model", False):
            pcm = PCM_Exporter(self, self.config)
            pcm.execute_pcm(self.config["pcm_evaluation_years"])
            
def read_input_yaml(yaml_file):
    '''
    Read input YAML file

    Parameters
    ----------
    yaml_file : str
        Path to the input YAML file.

    Returns
    -------
    dict
        Dictionary of input parameters.
    '''
    with open(yaml_file, 'r') as f:
        return yaml.safe_load(f)


if __name__ == '__main__':
    
    parser = argparse.ArgumentParser(description='Run Explan simulation with specified YAML configuration file.')
    parser.add_argument('yaml_file', type=str, help='Path to the input YAML file.')
    args = parser.parse_args()

    current_dir = os.getcwd()
    input_dict = read_input_yaml(args.yaml_file)

    data_file = os.path.join(current_dir, 'quest_planning','data_explan', input_dict['data_folder'])
    input_dict['data_dir'] = data_file
    if input_dict.get("time_varying_capacity_credit", False):
        if input_dict.get("regional_prm", False):
            input_dict['data_ls'] = ['bus','branch','cap_cred','capex_es','capex_l_es','capex_h_es','capex_tech','fuel','gen','gen_viz','load','scalars','solar','storage','tech','wind','policy','prm','solar_cand','wind_cand']#'disfact',
        else:
            input_dict['data_ls'] = ['bus','branch','cap_cred','capex_es','capex_l_es','capex_h_es','capex_tech','fuel','gen','gen_viz','load','scalars','solar','storage','tech','wind','policy', 'solar_cand','wind_cand']
    else:
        if input_dict.get("regional_prm", False):
            input_dict['data_ls'] = ['bus','branch','capex_es','capex_l_es','capex_h_es','capex_tech','fuel','gen','gen_viz','load','scalars','solar','storage','tech','wind','policy','prm','solar_cand','wind_cand']
        else:
            input_dict['data_ls'] = ['bus','branch','capex_es','capex_l_es','capex_h_es','capex_tech','fuel','gen','gen_viz','load','scalars','solar','storage','tech','wind','policy','solar_cand','wind_cand']

    exp = Explan(input_dict)
    exp.setup_data_handler()
    exp.load_data()
    exp.construct_load_blocks()
    exp.process_large_loads()  # Process large load data if enabled
    exp.run_optimizer()
    exp.view_results()
    exp.run_post_process()
    
    # to write the model.lp files...
    #exp.optimizer._model.write('model.lp', io_options={'symbolic_solver_labels': True})
    
    
    
