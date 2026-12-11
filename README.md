<a id="top"></a>

<div style="text-align: center;">
    <img src="quest_planning/images/pics/new_logo.png" width="500" height="250" alt="Quest_Logo_RGB" />
</div>

# **QuESt Planning**: A Long-term Power System Capacity Expansion Planning Tool Focused on Energy Storage Systems

Current release version: 2.0.0

## Table of Contents
- [Introduction](#intro)
- [Key Features of QuESt Planning](#key-features)
- [Getting Started](#getting-started)
- [Workflow of QuESt Planning Tool](#workflow)
    - [Data Preparation](#data_prep)
    - [Graphical User Interface](#gui_workflow)
    - [Advanced Simulations](#advanced)
    - [Large Load Modeling](#large-loads)
- [Examples](#examples)
- [Post-planning Reliability Assessment using ProGRESS](#progress)
- [Post-planning Production Cost Assessment using QuESt PCM](#pcm)
- [Tips for Running the QuESt Planning Tool](#tips)
- [Feedback](#feedback)
- [Citing QuESt Planning](#citation)
- [Development Status](#development-status)
- [Acknowledgements](#acknowledgement)

## Introduction 
<a id="intro"></a>

QuESt Planning is a capacity expansion planning model that identifies cost-optimal energy storage, resource, and transmission investments. This tool is part of the [QuESt Grid Planning Toolbox](https://www.sandia.gov/ess/tools-resources/quest/quest-grid-planning-toolbox), which is a suite of open source software tools including the Probabilistic Grid Reliability Analysis with Energy Storage Systems ([ProGRESS](https://github.com/sandialabs/snl-progress)) and the QuESt Production Cost Model [QuESt PCM](https://github.com/sandialabs/quest_pcm) tools. This tool is also availabile in [QuESt 3.0](https://github.com/sandialabs/snl-quest): Open-source Platform for Energy Storage Analytics developed by Sandia National Laboratories. Below is a high-level overview of the inputs and outputs of the QuESt Planning tool.
<div style="text-align: center;">
<img src = "quest_planning/images/readme/qp_overview.png" width="650" height="300" alt="overview" />
</div>
Long-term capacity expansion planning models are complex optimization models that require careful consideration of modeling assumptions and input data. Model build and solve times can vary significantly, from minutes to days, based on assumptions made while configuring the model inputs and the selection of solver. For more guidance, please refer to the Tips section.


[Back to Top](#top)
## Key Features of QuESt Planning
<a id="Key-features"></a>
Key features of the QuESt Planning tool include:

- **Optimization of Grid Investments:** Leverages a Pyomo-based optimization model to find the cost-optimal mix of generation, transmission, and storage.

- **Energy Storage System Evaluation:** Designed to evaluate a broad range of energy storage technologies and their role in the optimal mix of generation required to support system operations. Users are able to define energy storage technologies based on power and energy capacity cost, asset lifetime, round-trip efficiency, and other operational characteristics. 

- **Model Flexibility:** Supports various scenarios and sensitivity analyses to explore different investment portfolios and pathways.

- **Scenario-based Planning:** Allows users to develop multiple scenarios to evaluate planning sensitivities and scenarios.

- **User-Friendly Interface:** Simplifies the process of input data upload, planning model setup, scenario construction, model execution, and results interpretation.

- **Enhanced Visualizations:** The QuESt Planning tool provides several visualizations of the optimization model results, including optimal resource expansion plots, costs breakdowns, and interactive maps.

- **Large Load Modeling:** Model large electrical consumers (e.g., data centers, industrial facilities) with behind-the-meter generation (natural gas, battery storage), flexible demand curtailment, and custom hourly load profiles. Users can specify self-sufficiency requirements and deployment timelines.

[Back to Top](#top)
## Getting started
<a id="getting-started"></a>

### Prerequisites
- Python 3.11 or 3.12 (3.13+ not yet supported, some pinned dependencies have no wheels for it)

### Solver Installation

Ensure an optimization solver is installed on your machine. For best performance, use a commercial solver such as Gurobi and Cplex. Solvers to consider include:

**Commercial Solvers**
- [Gurobi](<https://www.gurobi.com/>)
- [Cplex](<https://www.ibm.com/products/ilog-cplex-optimization-studio>)

**Open-source Solvers**
- [GLPK](<https://www.gnu.org/software/glpk/>)
- [Clp](<https://github.com/coin-or/Clp>)
- [HiGHs](<https://highs.dev/#top>)

### Setting Up a Virtual Environment
1. Install `virtualenv` (if not already installed):
    ```bash
    python -m pip install virtualenv
    ```

2. Create a virtual environment (named `venv`):
    ```bash
    python -m virtualenv venv
    ```

3. Activate the virtual environment:
   - On Windows:
     ```bash
     .\venv\Scripts\activate
     ```
   - On Linux/Mac:
     ```bash
     source venv/bin/activate
     ```

### Cloning the Repository and Installing Dependencies
1. Clone the repository:
    ```bash
    git clone <repository_url>
    ```
   Replace `<repository_url>` with the URL of the QuESt Planning repository.

2. Navigate to the QuESt Planning Directory:
    ```bash
    cd path/to/quest_planning
    ```
   Replace `path/to/quest_planning` with the name of the directory where QuESt Planning was cloned.

3. Install Dependencies:
    ```bash
    python -m pip install -e .
    ```
### Run the QuESt Planning Tool
1. Once the dependencies are installed the QuESt Planning package is installed in the virtual environment is activated. You can run tool using the following command from any directory:

    ```bash
    python -m quest_planning
    ```

[Back to Top](#top)
## Workflow of QuESt Planning Tool<a id="workflow"></a>


The figure below provides the basic structure of the QuESt Planning tool. The input data are in the form of CSV files and more information can be found in the [Data Preparation](#data_prep) Section. There are two options for running the QuESt Planning tool: 

- Option A: [Graphical User Interface](#gui_workflow): This application is designed for smaller problems and allows for enhanced visualizations.

- Option B: [Advanced Simulations](#advanced): This command-line script is designed for larger problems and enables the use of remote computing for advanced simulations.

<div style="text-align: center;">
   <img src = "quest_planning/images/readme/qp_code_structure.png" width="750" height="450" alt="code" />
</div>


### Data Preparation<a id="data_prep"></a>
The input data is constructed via several CSV files. The QuESt Planning tool require the following CSV files with correct format in the `data_explan` folder within the `quest_planning` directory:

#### Power System Data

- [**bus.csv**](#bus)
- [**branch.csv**](#branch)
- [**gen.csv**](#gen)
- [**gen_viz.csv**](#gen_viz)
- [**tech.csv**](#tech)
- [**storage.csv**](#storage)
- [**load.csv**](#load)

#### Economic Data
- [**capex_tech.csv**](#capex)
- [**capex_es.csv**](#capex_es)
- [**fuel.csv**](#fuel)

#### VER Profile Data
- [**solar.csv**](#solar)
- [**solar_cand.csv**](#solar_cand)
- [**wind.csv**](#wind)
- [**wind_cand.csv**](#wind_cand)

#### Other Files
- [**policy,csv**](#policy)
- [**scalars.csv**](#scalars)


The CSV files and the associated data are structured as follows:

<a id="bus"></a>
### `bus.csv`

| Column       | Description                           |
|--------------|---------------------------------------|
| Number       | Bus number                     |
| Bus_name    | Bus name                         |
| Bus_number       | Bus number                            |
| Load_share   | Share of system peak load (%)               |
| LAT           | Latitude                |
| LON            | Longitude |

<a id="branch"></a>
### `branch.csv`

| Column       | Description                           |
|--------------|---------------------------------------|
| Line_Number    | Unique branch ID                      |
| From_Bus     | From Bus Number                           |
| From_Bus_Name    | From Bus Name                          |
| To_Bus       | To Bus Number                           |
| To_Bus_Name  | To Bus Name                             |
| Rating_F       | Forward Rating (MW)                            |
| Rating_B      | Backward Rating (MW)                             |
| R            | Branch resistance p.u.                |
| X            | Branch reactance p.u.                 |
| B            | Branch charging susceptance p.u. |
| Length       | Line length (miles)                             |
| Tx_Cost       | Transmission Cost                            |
| Tx_limit       | Transmission investment limit (MW)    |
| Lead_Time       | Transmission investment lead time (years)       |

<a id="gen"></a>
### `gen.csv`

| Column       | Description                           |
|--------------|---------------------------------------|
| Gen_num | Generator number                 |
| Gen_name      | Generator name |
| Bus_num       | Bus number where generator is located     |
| Bus       | Bus name where generator is located     |
| Tech            | Generator technology name          |
| Tech_Num            | Generator technology number           |
| Cap            | Generator installed capacity (MW) |
| MinCap            | Generator minimum stable level (MW) |
| CandCap           | Generator maximum annual investible capacity (MW) |
| SystCap           | Generator maximum total investible capacity (MW) |
| PlannedYr     | Planned year for operation |
| RetCap     | Generator planned retirement capacity (MW) |
| RetYr    | Generator planned retirement year |
| CapCred    | Capacity credit (%) |
| LeadTime    | Lead time required from investment to operation (not used) |
| YearAvail    | Eligible year for investment |
| HR    | Generator heat rate at maximum output (MMBTU/MWhr) |
| FOM    | Fixed Operating & Maintenance Cost (\$/MW) |
| VOM    | Variable Operating & Maintenance Cost (\$/MWh) |
| PTC    | Production tax credit (\$/MWh) |
| ITC    | Investment tax credit (\$/MW) |
| Lifetime    | Generator lifetime (years) |
| Ramp    | Generator ramp rate (%) |
| FOR    | Forced Outage Rate (%) |
| CO2    | CO2 emission rate (MMTons/MWhr)) |
| SO2    | SO2 emission rate (MMTons/MWhr)) |
| NO2    | NCO2 emission rate (MMTons/MWhr)) |
| TransAdder    | Transmission cost adder(\$/MW)) |


<a id="gen_viz"></a>
### `gen_viz.csv`

| Column       | Description                           |
|--------------|---------------------------------------|
| Gen_num | Generator number                 |
| Gen_name      | Generator name |
| Bus_num       | Bus number where generator is located     |
| Bus       | Bus name where generator is located     |
| Tech            | Generator technology name          |
| Tech_Num            | Generator technology number           |
| LAT           | Latitude                |
| LON            | Longitude |

<a id="tech"></a>
### `tech.csv`

| Column       | Description                           |
|--------------|---------------------------------------|
| Num | Technology number                  |
| Tech         | Name of the technology (e.g., solar, wind) |
| Tech_Name | Technology name                  |
| Tech ID   | Unique technology ID                     |
| Tech_Num | Technology number                  |
| LeadTime    | Lead time required from investment to operation (not used) |
| CandCap           | Generator maximum annual investible capacity (MW) |
| SystCap           | Generator maximum total investible capacity (MW) |
| RampRate    | Generator ramp rate (%) |
| FOM    | Fixed Operating & Maintenance Cost (\$/MW) |
| VOM    | Variable Operating & Maintenance Cost (\$/MWh) |
| PTC    | Production tax credit ($/MWh) |
| ITC    | Investment tax credit ($/MW) |
| CapCred    | Capacity credit (%) |
| Lifetime    | Generator lifetime (years) |
| YearAvail    | Eligible year for investment |

<a id="storage"></a>
### `storage.csv`

| Column       | Description                           |
|--------------|---------------------------------------|
 Gen_num | Generator number                 |
| Gen_name      | Generator name |
| Tech            | Generator technology name          |
| Tech_Num            | Generator technology number           |
| RTE            | Round-trip efficiency (%)          |
| Min_Duration            | Minimum duration (hours)           |
| Max_Duration            | Maximum duration (hours)           |

<a id="load"></a>
### `load.csv`

| Column       | Description                           |
|--------------|---------------------------------------|
| datetime     | mm/dd/yy hh:mm                           |
| year       |  yy         |
| day       |  mm/dd/yy                      |
| hour      | hh  |
| load_forecast #1    | Load forecast #1 |
| load_forecast #2    | Load forecast #2 |
| ...    | Add additional load forecasts as desired |


<a id="capex"></a>
### `capex_tech.csv`

| Column       | Description                           |
|--------------|---------------------------------------|
| Tech_Num            | Generator technology number      |
| Tech_Name           | Generator technology name          |
| Year 1        | Year 1 capital costs (\$/MW)          |
| Year 2      | Year 2 capital costs (\$/MW)      |
| ...      | Add up to year N capital costs (\$/MW)      |

<a id="capex_es"></a>
### `capex_es.csv`

| Column       | Description                           |
|--------------|---------------------------------------|
| Tech_Num            | Generator technology number      |
| Tech_Name           | Generator technology name          |
| Cost           | Cost type (i.e. power or energy)          |
| Year 1        | Year 1 capital costs (\$/MW or \$/MWh)          |
| Year 2      | Year 2 capital costs (\$/MW or \$/MWh)      |
| ...      | Add up to year N capital costs (\$/MW or \$/MWh)      |

High and low ES cost trajectories can be created from `capex_es.csv` and name `capex_h_es.csv` and `capex_l_es.csv`, respectively.

<a id="fuel"></a>
### `fuel.csv`

| Column       | Description                           |
|--------------|---------------------------------------|
| Gen_Num            | Generator number      |
| Gen_Name            | Generator name      |
| Bus            | Bus where generator is located      |
| Tech           | Generator technology name          |
| Year 1        | Year 1 fuel costs (\$/MMBTU)          |
| Year 2      | Year 2 fuel costs (\$/MMBTU)      |
| ...      | Add up to year N fuel costs (\$/MMBTU)      |

<a id="solar"></a>
### `solar.csv`

| Column       | Description                           |
|--------------|---------------------------------------|
 datetime     | mm/dd/yy hh:mm                           |
| year       |  yy         |
| day       |  mm/dd/yy                      |
| solar gen #1    | Solar plant #1 |
| solar gen #2    | Solar plant #2 |
| ...    | Add additional solar profiles to match solar generators |

<a id="solar_cand"></a>
### `solar_cand.csv`

| Column       | Description                           |
|--------------|---------------------------------------|
 datetime     | mm/dd/yy hh:mm                           |
| year       |  yy         |
| day       |  mm/dd/yy                      |
| solar gen #1    | Candidate solar plant #1 |
| solar gen #2    | Candidate solar plant #2 |
| ...    | Add additional candidate solar profiles to match solar generators |
<a id="wind"></a>
### `wind.csv`

| Column       | Description                           |
|--------------|---------------------------------------|
 datetime     | mm/dd/yy hh:mm                           |
| year       |  yy         |
| day       |  mm/dd/yy                      |
| wind gen #1    | wind plant #1 |
| wind gen #2    | wind plant #2 |
| ...    | Add additional wind profiles to match solar generators |

<a id="wind_cand"></a>
### `wind_cand.csv`

| Column       | Description                           |
|--------------|---------------------------------------|
 datetime     | mm/dd/yy hh:mm                           |
| year       |  yy         |
| day       |  mm/dd/yy                      |
| wind gen #1    | Candidate wind plant #1 |
| wind gen #2    | Candidate wind plant #2 |
| ...    | Add additional candidate wind profiles to match solar generators |

<a id="policy"></a>
### `policy.csv`

| Column       | Description                           |
|--------------|---------------------------------------|
| Policy ID    | Unique policy ID                      |
| Name         | Name of the policy                    |
| Type         | Type of policy (e.g., subsidy, tax)  |
| Impact       | Expected impact on the energy system  |

<a id="scalars"></a>
### `scalars.csv`

| Column       | Description                           |
|--------------|---------------------------------------|
| Scalar   | Scalar name                      |
| Value         | Scalar value         |
| Unit        | Unit        |

[Back to Workflow Options](#workflow)

### User-Interface Workflow<a id="gui_workflow"></a>
The following section provides details on the workflow of the QuESt Planning user interface.

<!--<img src = "images/readme/qp_workflow.png" width="750" height="500" alt="workflow" />-->

#### 1. Start
Upon executing the `quest_planning` package, a landing page will appear. The `Documentation` button will provide access to this `README.md` file in a separate dialog window. To start using the tool press the `Start` button.

<img src = "quest_planning/images/readme/gui_tutorial/start_page.png" width="600" height="500" alt="Start" />

#### 2. Power System Data 
In the `Power System Data` page, the corresponding CSV data will be uploaded and processed via the data handler in the backend of the tool. To begin, the user must navigate to the correct directory where all CSV files are located. Use the `Browse` button to open File Explorer. The user should also fill in the `System Name` text box with the desired name. The `System name` will be used to name saved files, plots, and scenarios.

<img src = "quest_planning/images/readme/gui_tutorial/power_system_data_1.png" width="600" height="500" alt="Power System Data" />

Once the correct directory is selected, click `Open`. Upon clicking a breakdown of the system information will appear as follows:

<img src = "quest_planning/images/readme/gui_tutorial/power_system_data_upload.png" width="600" height="500" alt="Power System Data" />

Once the data is collected, click `Next`.
#### 3. Planning Model Setup 
In the `Planning Model Setup` page, the user can define the modeling assumptions to be fed to the optimizer. Select the `Begin Year` and the `End Year` for the simulation. Then click the `Select Simulation Years` button and a separate dialog button will open.

<img src = "quest_planning/images/readme/gui_tutorial/planning_model_setup.png" width="600" height="500" alt="Planning Model Setup" />

Select the years desired for the planning model simulation or select `All Years`. Click `OK` to save the years. 

<img src = "quest_planning/images/readme/years_dialog.png" width="350" height="300" alt="Planning Model Setup" />

Select the desired `Transmission Model`. Currently the tool supports the transportation ("pipes & bubbles") modeling of transmission systems. Future releases will support copper sheet and DC power flow capabilities. 

Select the desired `Temporal Resolution`. For quicker simulations, select `Seasonal Blocks`. More advanced features include `Representative Weeks` and `8760 Analysis`, which will be upcoming in a future release.

Select a desired `Annual Discount Rate`, which will be used for the net-present value calculations, and the `Base Currency Year`, which is used to scale costs based on the input data provided in the CSV files.

Once complete, the planning model setup will be populated in tab window as follows:

<img src = "quest_planning/images/readme/gui_tutorial/planning_model_setup_complete.png" width="600" height="500" alt="Planning Model Setup" />

When the planning model is setup, click `Next`.
#### 4. Scenario Builder
In the `Scenario Builder` page, users are able to design and modify scenarios based on several planning uncertainties. To begin, specify a `Scenario Name` which will be used for file identification when printing the results.

Select a `capital cost trend used` for the energy storage capital costs. These capital cost trends are specified in the input CSV files.

Select a `Load Forecast`.

Select a `Future Generation Mix` or create a new policy. 

`Transmission Expansion` will allow for the co-optimization of the generation and transmission expansion. This feature is in testing will be released in a later version.

<img src = "quest_planning/images/readme/gui_tutorial/scenario_builder.png" width="600" height="500" alt="Scenario Builder" />

To select the candidate technologies click the `Candidate Technologies` buttons. The below window will appear. 

<img src = "quest_planning/images/readme/gui_tutorial/candidate_technologies.png" width="350" height="350" alt="Scenario Builder" />

Select the `default` technologies, combination of the candidate technologies, or a `Custom` technology. If a `Custom` technology is selected, the following window will appear:

<img src = "quest_planning/images/readme/gui_tutorial/custom_candidate_technologies.png" width="450" height="350" alt="Scenario Builder" />

When completed selecting candidate technologies, press `OK`.

Once the scenario is built the window should look like the below:

<img src = "quest_planning/images/readme/gui_tutorial/scenario_builder_complete.png" width="600" height="500" alt="Scenario Builder" />

If desired, click `View Scenario`. This will generate a planning model and scenario information breakdown page. Click 'Save Scenario` to save this page to a text file. This is useful to keep track of the scenarios if evaluating several scenarios. 

<img src = "quest_planning/images/readme/gui_tutorial/save_scenario.png" width="600" height="500" alt="Scenario Builder" />

When completed building the scenario, click `Next`. 

#### 5. Execute Model
In the `Execute Model` page, the optimization model will be built and solved. First, select a location to save the results. If a results folder is not selected, a folder in the main directory will be created. 

Specify the solver to be used for the optimization. For best performance, select `Gurobi`. Ensure that you have the solver installed correctly.

Click 'Build' to build the optimization model.

<img src = "quest_planning/images/readme/gui_tutorial/execute_model.png" width="600" height="500" alt="Execute Model" />

Progress will appear in the window as shown below. Once the Pyomo model has been built, click `Solve`.

<img src = "quest_planning/images/readme/gui_tutorial/execute_model_running.png" width="600" height="500" alt="Execute Model" />

Once, the model has solved. The user will be notified and prompted to go to the `Results Viewer` page by clicking `Next`.

#### 6. Results Viewer

The `Results Viewer` page is designed to provide high-level results including a breakdown of total costs, optimal installed resource capacities, and energy storage power and energy capacities throughout the planning horizon.

On the left, users can navigate to the `Results` directory to view the results that are generated by QuESt Planning. To view the results, drag and drop the files into the workspace on the right, as shown in the following figure. 

<!--To begin, click `Collect Results`. This will populate the cost results in a table and save all plots to the desired results file. 

Click `Generate Plots` to display the stacked bar charts for the optimal installed resource capacities and energy storage power and energy capacities throughout the planning horizon. 

Click `Open Results Folder` to open the results folder in File Explorer. 

Click `Open Maps` to open the subfolder containing several maps with generation and energy storage siting visualizations. 

Click `Save Results` to save the raw results of the optimization model to an Excel file. Further analysis of results can be performed with the results via the Excel files.
-->

<img src = "quest_planning/images/readme/gui_tutorial/results_page.png" width="600" height="500" alt="Results Viewer" />

An interactive map viewer and scenario viewer are under construction. The detailed results are located in the Excel file that is generated upon execution in the `Results` folder. 

[Back to Top](#top)

[Back to Workflow Options](#workflow)

### Advanced Simulations<a id="advanced"></a>

For users seeking to analyze more complex scenarios or larger power systems, QuESt Planning offers the capability to run simulations through script-based execution without the use of the GUI. This approach is particularly beneficial for users leveraging the computational power of remote servers or High-Performance Computing (HPC) systems, which provide significantly more memory and processing capabilities than typical desktop environments.

#### Prerequisites

Ensure you have SSH access to the remote server if you wish to execute the script in and that Python is installed on the system.

#### Running Command-line Advanced Simulations

To initiate an advanced simulation, users can execute the `explan_simulation.py` script from the command line. This script is designed to process large datasets and complex simulation parameters efficiently.

##### 1. Create and Activate a Virtual Environment: 
1. Install `virtualenv` (if not already installed):
    ```bash
    pip install virtualenv
    ```

2. Create a virtual environment (named `venv`):
    ```bash
    virtualenv venv
    ```

3. Activate the virtual environment:
   - On Windows:
     ```bash
     .\venv\Scripts\activate
     ```
   - On Linux/Mac:
     ```bash
     source venv/bin/activate
     ```

##### 2. Navigate to the QuESt Planning Directory: 
1. Navigate to the QuESt Planning Directory:
    
    ```bash
    cd path/to/quest_planning
    ```
   Replace `path/to/quest_planning` with the name of the directory where QuESt Planning was cloned.

   Ensure the `explan_simulation.py` script is located in the same home directory.

2. Install Dependencies:
    ```bash
    pip install -e .
    ```

##### 3. Configure the Input File: 

 Before running the simulation, configure an `input.yaml` file with the specific simulation parameters. Open the file in a text editor and adjust the settings according to your scenario and planning model requirements. The required parameters are detailed in the test case provided. The configuration files are located in the `config` folder.

##### 4. Run the simulation:  
Once the configuration file is complete, run the `explan_simulation.py` file to initiate the simulation. 

```bash
python -m quest_planning.explan_simulation /path/to/input.yaml
```
Ensure that the `/path/to/input.yaml` is the correct location of the configuration file.

##### 5. Monitor the simulation:
The progress of the model build and the optimization solve will be provided in the command terminal. It is suggested to periodically monitor the progress throughout the simulation. 

##### 6. Access Results:
Once the model has solved, navigate to the `Results` directory to access results and visualizations. 

[Back to Top](#top)

### Large Load Modeling
<a id="large-loads"></a>

QuESt Planning includes advanced capabilities for modeling large electrical loads such as data centers, industrial facilities, or other significant consumers. This feature enables detailed analysis of how large loads interact with the grid and their onsite generation resources.

#### Feature Overview

Large loads can be configured with:

- **Custom Load Profiles**: Hourly electrical demand data (8760 hours per year)
- **Behind-the-Meter Generation**: 
  - Natural gas generators
  - Battery energy storage systems (BESS)
- **Flexible Demand**: Optional load curtailment capability (up to 25% by default)
- **Self-Sufficiency Requirements**: Minimum fraction of energy that must be met by onsite resources
- **Deployment Timeline**: Specify when large loads come online during the planning horizon

#### Configuration Example

Enable large load modeling in your YAML configuration file:

```yaml
#***************Large Load Configuration********************
large_load_option: True           # Enable the feature
large_load_flex: True             # Allow demand curtailment
ll_self_sufficiency: 0.0          # Min fraction from onsite (0.0-1.0)
large_load_growth: 0              # Annual load growth rate

large_loads:
  - id: LL_1                      # Unique identifier
    bus: 111                      # Bus number for connection
    capacity_mw: 500              # Peak capacity in MW
    deploy_year: 2040             # Year load comes online
    profile_file: datacenter.csv  # Hourly profile (see format below)
    profile_type: normalized      # "normalized" (0-1) or "absolute" (MW)
    
    onsite_resources:
      ng:                         # Natural gas generation
        candidate: true
        max_capacity_mw: 200
      
      bess:                       # Battery storage
        candidate: true
        max_energy_mwh: 800
        max_power_mw: 200
```

#### Load Profile CSV Format

Profile files must be placed in `quest_planning/data_explan/{data_folder}/large_loads/`

**Requirements:**
- **Exactly 8760 rows** (one per hour of the year)
- **Required column**: `normalized` (for normalized profiles)
- Values must be between 0.0 and 1.0 for normalized profiles

**Example format:**
```csv
datetime,year,month,day,hour,normalized
1/1/2020 0:00,2020,1,1,1,0.578199
1/1/2020 1:00,2020,1,1,2,0.578187
1/1/2020 2:00,2020,1,1,3,0.578176
...
(8760 total rows)
```

#### Self-Sufficiency Parameter

The `ll_self_sufficiency` parameter (0.0 - 1.0) controls how much energy must be provided by onsite resources:

- **0.0**: No requirement (default) - Load can be 100% grid-supplied
- **0.5**: At least 50% of annual energy from onsite generation
- **0.8**: At least 80% of annual energy from onsite generation  
- **1.0**: 100% self-sufficient (all energy from onsite resources)

#### Working Example

A complete working example is provided:
- **Config**: `quest_planning/config/input_rts_nodal_base_large_loads.yaml`
- **Data**: `quest_planning/data_explan/rts_csv_data_large_loads/large_loads/`

To run the example:
```bash
python -m quest_planning.explan_simulation quest_planning/config/input_rts_nodal_base_large_loads.yaml
```

For detailed documentation including troubleshooting, advanced options, and CSV specifications, see: `quest_planning/data_explan/*/large_loads/README.md`

[Back to Top](#top)

## Examples<a id="examples"></a>

A test case is included with the initial release of QuESt Planning. The test case includes the [**IEEE RTS-GMLC synthetic grid**](<https://github.com/GridMod/RTS-GMLC>) which is a publicly available test system that is derived from IEEE RTS-96 test system. Figure 1 displays the nodal model of the RTS-GMLC test case that can be used for advanced simulations. Figure 2 provides a highly aggregated zonal RTS GMLC system that can be used for simple and quick simulations. 

<img src = "quest_planning/images/readme/rts_gmlc.png" width="600" height="450" alt="RTS-GMLC" />

**Figure 1:** IEEE RTS-GMLC Test Case nodal model

<img src = "quest_planning/images/readme/RTS_map.png" width="600" height="450" alt="RTS-GMLC-zonal" />

**Figure 2:** IEEE RTS-GMLC Test Case zonal model

The `data_explan` folder contains the RTS-GMLC test cases in the required format to run the QuESt Planning simulations. The nodal system is in the `rts_csv_data` folder and the zonal model is in the `rts_csv_data_zonal`. For Option A, which deploys the graphical user interface, follow the instructions detailed in the [**User-Interface Workflow**](#gui_workflow) section. For Option B, the advanced simulation option, follow the instructions detailed in the [**Advanced Simulations**](#advanced) section. The configuration files for a base case simulation of the nodal and zonal models are called `input_rts_nodal_base.yaml` and `input_rts_zonal_base.yaml`, respectively. These files are located in the `config` folder.  

## Post-Planning Reliability Assessment Using PRoGRESS<a id="progress"></a>

<img src = "quest_planning/images/readme/ProGRESS_exporter_outline.png" width="700" alt="RTS-GMLC-zonal" />


QuESt Planning now features a direct pipeline to the [ProGRESS](<https://github.com/sandialabs/snl-progress/>) tool, a probabilistic reliability assessment framework. This feature enables users to evaluate reliability indices for selected investment years once the generation and transmission investment decisions have been obtained from QuESt Planning. The module translates QuESt Planning’s investment decision variables into the CSV and configuration files required by ProGRESS, and then executes ProGRESS simulations according to user-defined settings. This feature is currently available only for command line simulations in [explan_simulation.py](./quest_planning/explan_simulation.py). Follow the following steps to evaluate reliability using the ProGRESS tool:
- **Run the ProGRESS installer:** From the project root directory, run the following command to install ProGRESS within Quest Planning repo.  
```bash
python -m quest_planning.progress.progress_installer install
```

- **Populate required parameters in the config file:** The config `input.yaml` file must contain the following parameters:

| Parameter      | Comments                   |
|--------------|-----------------------------------|
|`run_reliability_assessment`| Set to True to run the post-processing reliability assessment; set to False to skip it.|
|`rel_evaluation_years`| Investment years for which you want to evaluate reliability.|
|`progress_sim_mode`| Select spatial fidelity for the ProGRESS tool ("Copper Sheet", "Nodal", or "Zonal").|
|`ren_data_dir`| (Optional) Downloading wind and solar data every run can get very expensive computationally. Use this option to provide path to processed solar and wind data from previous runs. Leave empty if data download is necessary. Example "C:/quest_planning/data_explan/data_for_PRoGRESS/Nodal".
|`num_sample_paths`| Select the number of sample years to obtain reliability indices.|
|`num_hours`| Select the number of simulation hours within each sample.|
|`num_mpi_processes`| Leverage message passing interface to simulate sample years in parallel. Leave as 0 to use sequential simulation.|

- **Run explan_simulation.py**: Run the simulation with the configuration above via the command line:
```bash
python -m quest_planning.explan_simulation /path/to/input.yaml
```

- **Navigate to the `Reliability_Assessment` subfolder for results:** Users can access reliability indices, within the `Reliability_Assessment` subfolder inside the main `Results` folder generated by QuESt Planning. 

<img src = "quest_planning/images/readme/ProGRESS_exporter.png" width="600" alt="RTS-GMLC-zonal" />

[Back to Top](#top)

## Post-Planning Production Cost Assessment Using QuESt PCM<a id="pcm"></a>

QuESt Planning also features a direct pipeline to the [QuESt PCM](<https://github.com/sandialabs/quest_PCM/>) tool, a production cost modeling (PCM) framework. This feature enables users to perform detailed operational simulations for selected investment years once the generation and transmission investment decisions have been obtained from QuESt Planning. The module translates QuESt Planning’s investment decision variables into the files required by QuESt PCM, and then executes PCM simulations according to user-defined settings. This feature is currently available only for command line simulations in [explan_simulation.py](./quest_planning/explan_simulation.py). Follow the following steps:

- **Run the PCM installer:** From the project root directory, run the following command to install QuESt PCM within Quest Planning repo.  
```bash
python -m quest_planning.pcm.pcm_installer install
```

- **Populate required parameters in the config file:** The config `input.yaml` file must contain the following parameters:

| Parameter      | Comments                   |
|--------------|-----------------------------------|
|`run_production_cost`| Set to True to run the post-processing PCM simulation; set to False to skip it.|
|`pcm_evaluation_years`| Investment years for which you want to perform PCM on.|
|`detailed_pcm_gen_data`| If set to True, users need to populate ``pcm_gen.csv`` in ``Data`` folder with detailed heat rates, startup fuel, etc. Else, default generator data are populated.|
|`mipgap`| Select the MIP gap for QuESt PCM's MILP simulation, default is 1%.|
|`pcm_hours`| Select the number of simulation hours, default is 8760 hours.|
|`pcm_start_date`| Select the start mm/dd for PCM siluation, default is 01/01.|

- **Run explan_simulation.py**: Run the simulation with the configuration above via the command line:
```bash
python -m quest_planning.explan_simulation /path/to/input.yaml
```

- **Navigate to the `Production_Cost` subfolder for results:** Users can access PCM results, within the `Production_Cost` subfolder inside the main `Results` folder generated by QuESt Planning. 

<img src = "quest_planning/images/readme/pcm.png" width="600" alt="RTS-GMLC-zonal" />

[Back to Top](#top)

### Data Sources & Data Preparation Tools

The QuESt Planning tool requires several data to run simulations. Listed below are common data sources that can be used to develop test cases for QuESt Planning:

#### Economic Data
- [**Annual Technology Baseline**](<https://atb.nrel.gov/>): provides cost and performance data for new and existing resources (developed by the National Renewable Energy Laboratory)
- [**Energy Storage Cost and Performance Database**](<https://www.pnnl.gov/ESGC-cost-performance>): provides cost and performance data for a variety of energy storage technologies (developed by Pacific Northwest National Laboratory)
- [**Energy Storage Pricing Survey**](<https://www.osti.gov/biblio/1866526>): provides a standardized reference system prices various energy storage technologies with different power and energy ratings. (Sandia National Laboratories)
- [**Annual Energy Outlook**](<https://www.eia.gov/outlooks/aeo/data/browser/>): provides regional projections of energy supply, demand, and fuel prices out to 2050 (developed by the Energy Information Administration)

#### Weather Data

- [**National Solar Radiation Database**](<https://nsrdb.nrel.gov/>): hourly and half-hourly timeseries of solar irradiance in the U.S. and select countries (developed by the National Renewable Energy Laboratory)

- [pvlib](<https://github.com/pvlib/pvlib-python>): python-based package that includes a set of functions and classes used for simulating the performance of PV systems (developed by Sandia National Laboratories)

- [**Wind Integration National Dataset (WIND) Toolkit**](<https://www.nrel.gov/grid/wind-toolkit.html>): provides computer model-based meteorological conditions and calculated turbine power for the continental U.S. (developed by the National Renewable Energy Laboratory)

#### Generator Performance Data

- [**Form EIA-860**](<https://www.eia.gov/electricity/data/eia860/>): provides generator-level specific information about existing and planned generators (1 MW or greater)(developed by the Energy Information Administration)

#### Demand Data

- [**Form No. 714**](<https://www.ferc.gov/industries-data/electric/general-information/electric-industry-forms/form-no-714-annual-electric/data>): provides balancing authority and planning area generation, actual and scheduled power transfers, and load. (Provided by the Federal Energy Regulatory Commission)

Additional test cases are under further development and will be included in future releases.

[Back to Top](#top)
## Tips for Running the QuESt Planning Tool<a id="tips"></a>

The advanced simulations could be exceptionally difficult to solve based on the configuration of the model. There are several tips to consider when facing difficulties with solving:

- ***Simplify the Model:*** Too increase tractability and decrease complexity, try limiting the number of variables or constraints. Examples include reducing the number of candidate technologies, reducing simulation years, altering the transmission model constraints, or selecting a less-complex temporal resolution. 

- ***Adjust Solver Settings:*** Adjust the solver parameters to explore different methods to improve the solver's performance. Alternatively, explore different solvers with varying capabilities based on the model formulation. Please refer to the corresponding solver documentation for more information and guidance. 

- ***Review Model Formulation:*** Carefully review the model formulation to identify logical errors or constraints that are too restrictive.
[Back to Top](#top)

## Citing QuESt Planning
If you use QuESt Planning in your research, please cite the following paper:

C. J. Newlun, A. Bera, D. Pandit, G. Cuello-Polo, W. Olis, A. Lopez, "QuESt Planning: A Long-term Capacity Expansion Planning Tool for Energy Storage Systems & Modeling Flexibility," 2026 IEEE Electrical Energy Storage Applications and Technologies Conference (EESAT), Tucson, AZ, USA, 2026, pp. 1-5, doi: 10.1109/EESAT65054.2026.11404097.

@INPROCEEDINGS{11404097,
  author={Newlun, Cody J. and Bera, Atri and Pandit, Dilip and Cuello-Polo, Gustavo and Olis, Walker and Lopez, Andres and Pomeroy, Yung-Jai and Nguyen, Tu},
  booktitle={2026 IEEE Electrical Energy Storage Applications and Technologies Conference (EESAT)}, 
  title={QuESt Planning: A Long-term Capacity Expansion Planning Tool for Energy Storage Systems & Modeling Flexibility}, 
  year={2026},
  volume={},
  number={},
  pages={1-5},
  doi={10.1109/EESAT65054.2026.11404097}}

[Back to Top](#top)
## Feedback
<a id="feedback"></a>
Please submit feedback, issues, and suggestions, through the [Issues](<https://github.com/codynewlun/quest_planning/issues>) page. For more information, please reach out to the project developer Cody Newlun (cjnewlu@sandia.gov).

[Back to Top](#top)

## Development Status & Future Updates
<a id="development-status"></a>

The QuESt Planning tool is under active development and more features will be included in future releases. the QuESt Planning tool will be integrated into the [QuESt 3.0](https://github.com/sandialabs/snl-quest), an open-source platform for energy storage analytics, where it will be available to be installed and integrated with other tools available in the QuESt platform. 

Future updates to QuESt Planning that are being considered include:

- *Improved reliability and resilience constraints*
- *Technology-specific energy storage models*
- *Enhanced temporal resolution*
- *Improved transmission models & investment options*
- *Improved generation modeling*
- *Improved GUI & scenario viewer*

[Back to Top](#top)
## Acknowledgment
<a id="acknowledgement"></a>
The QuESt Planning tool is developed and maintained by the [Energy Storage Analytics Group](<https://energy.sandia.gov/programs/energy-storage/analytics/>) at [Sandia National Laboratories](<https://www.sandia.gov/>).

Project team:
- Cody Newlun (cjnewlu@sandia.gov)
- Atri Bera
- Dilip Pandit
- Gustavo Cuello-Polo
- Andres Lopez Ramirez
- Yung-Jai Pomeroy
- Tu Nguyen
- Walker Olis

This material is based upon work supported by the **U.S. Department of Energy, Office of Electricity (OE), Energy Storage Division**.

<img src = "quest_planning/images/logo/SNL_Stacked_Black_Blue.jpg" width="275" height="100" alt="DOE" />

<!--<img src = "images/logo/DOE_Logo_Color.png" alt="DOE" />-->

[Back to Top](#top)
## License

Please see the [LICENSE](<https://github.com/sandialabs/quest_planning/blob/main/LICENSE>) file. 

[Back to Top](#top)
