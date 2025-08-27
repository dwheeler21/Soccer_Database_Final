# socceranalytics
Basic application to store player soccer data exported from HUDL into a MySQL database using Python


# SETUP
1. Create the tables for the MySQL database by running the sql script (via MySQL Workbench or other) database_schema.sql found in the "design" folder.
Note that this script can be run under any database schema name, but the script has "ccsc" as its current database schema

2. Run the team_inserts.sql script (via MySQL Workbench or other) to load the CCSC and opponent test teams into the database. It can be found in the "sql" folder.

3. If using VisualStudio code to run the hudl-match-xml-loader.py pythong script, you can use the launch.json file to run the loads. It contains 8 example data load configurations. It is also a good place to identify what parameters are required to run the program.

4. File format: The HUDL XML file has a format that provides the loader program with metadata such as the team name, the opponent's team name (as specified in HUDL), the date of the match, wehther the team is home or away, the year, season and league the match is played in.
The file format an underscore "_" as the delimiting character and has the following layout:
<Team name> _ <opponent team name> _ <date> _ <league> _ <home/away> _ <year> _ <season>.xml

Example:
2011 Boys Academy_Galaxy 2011 Boys E64_2025-05-15_E64_home_2025_spring.xml