#################################################################
# This python script reads an XML file from HUDL which contains
# soccer match data. Then it loads that match data into the 
# database
#
# author: Dillon Wheeler
#
#################################################################

from lxml import etree
from dataclasses import dataclass
from datetime import datetime
import argparse
import decimal
import logging
import logging.handlers
import time
import random
import mysql.connector
from mysql.connector.connection import MySQLConnection


LOGGER: logging.Logger

@dataclass
class PlayerRecord:
    player_id: int
    player_first_name: str
    player_last_name: str
    player_num: str
    team: str

@dataclass
class PlayerStatRecord:
    player_first_name: str
    player_last_name: str
    player_num: str
    team_id: int
    event_id: int
    # event_type values: pass, ballOut (no values, just timestamp), setPiece, foul, cross, offside, goalkeeping
    event_type: str
    # event_sub_type values: "penaltyShootout" for foul event_type
    # event_sub_type values: "throw, punt" for goalKeeping event_type 
    event_sub_type: str
    start_time: decimal.Decimal
    end_time: decimal.Decimal
    event_loc_x: decimal.Decimal
    event_loc_y: decimal.Decimal
    start_loc_x: decimal.Decimal
    start_loc_y: decimal.Decimal 
    end_loc_x: decimal.Decimal
    end_loc_y: decimal.Decimal
    event_result:str
    hudl_player_id: int
    player_jersey: str
    stat_team_name: str
    event_violation: int

@dataclass
class MatchInfoRecord:
    team_name: str
    opponent_team_name: str
    season: str
    year: str
    match_date: str
    is_home_team: str
    league: str


class NoResultError(RuntimeError):
    pass

class MultipleResultsError(RuntimeError):
    pass
#################################################################
# validates the arguments passed into this python script
#################################################################
def validate_args():

    parser = argparse.ArgumentParser(description="Process user information.")

    # the xml file to be loaded with full path if not in the same directory as this python script
    parser.add_argument('--xmlfile', type=str, required=True, help='xml file name with path')
    # the xml schema to validate the xml file against. specify the full path if not in the same directory as this python script
    parser.add_argument('--xmlschema', type=str, required=True, help='xml schema file name with path')
    # the directory to put the logs into
    parser.add_argument('--logdir', type=str, required=True, help='the directory to put the logs into')   
    # the directory in which the xml and schema files are located
    parser.add_argument('--xmldir', type=str, required=True, help='the directory in which the xml and schema files are located')         
    # the name of the club that is being analyzed - HUDL uses this as a prefix in the XML file so we need to to read the data
    parser.add_argument('--hudl_clubname', type=str, required=True, help='name of the club being analyzed in the hudl data')    
    # the database host or ip address
    parser.add_argument('--db_host', type=str, required=True, help='the dns name or ip address of the database')
    # the database port 
    parser.add_argument('--db_port', type=int, required=True, help='the port for the database connection')
    # # the database user 
    parser.add_argument('--db_user', type=str, required=True, help='the database user to connect as')
    # # the password for the database user 
    parser.add_argument('--db_password', type=str, required=True, help='the password for the database user')
    # # the database name to use
    parser.add_argument('--db_name', type=str, required=True, help='the name of the database to connect to')
    # # the name of the team in the database    
    #parser.add_argument('--team_name', type=str, required=True, help='the name of the team in the database')  
    # # the name of the team in the database    
    # parser.add_argument('--opponent_name', type=str, required=True, help='the name of the opposing team as it exists in the XML file')      
    # # the season this game is played in database    
    # parser.add_argument('--season', type=str, required=True, help='the season this game was played in e.g. Spring Fall Summer')   
    # # the season this game is played in database    
    # parser.add_argument('--year', type=int, required=True, help='the year game was played in. This is used to look up the team in the team_season table')            
    # identifies the oppoenent team id as defined in the database  
    # parser.add_argument('--match_date', type=str, required=True, help='the date the match was held in YYYY-MM-DD  e.g. 2025-05-03')   
    # identifies whether the team identified in the argument team_name is the home team for the match
    # parser.add_argument('--is_home_team', action=argparse.BooleanOptionalAction) 
    # The goalies first name. The goal keeper is not identified in Hudl so we need to provide it
    parser.add_argument('--goalkeeper_first_name', type=str, required=False, help='The goalies first name. The goal keeper is not identified in Hudl so we need to provide it')  
    # The goalies last name. The goal keeper is not identified in Hudl so we need to provide it
    # parser.add_argument('--goalkeeper_last_name', type=str, required=False, help='The goalies last name. The goal keeper is not identified in Hudl so we need to provide it')          
    # runs without loading but identifies any issues in the XML file or data contained in the file
    parser.add_argument('--auditmode', type=str, required=False, help='runs without loading indicating any issues in the xml file')
    # identifies the opponent team id as defined in the database
    # parser.add_argument('--opponent_team', type=str, required=False, help='the name the oppoent team in the database')   

    args = parser.parse_args()    

    #try:
    #    date_format = "%Y-%m-%d"
    #    dt_obj = datetime.strptime(args.match_date,date_format)
    #except ValueError as e:
    #    raise SystemExit(f"[ERROR] Bad date format: {e}")   

    #if not args.is_home_team:
    #    args.is_home_team = False 

    return args   

#################################################################
# creates a file logger for errors and messages
#################################################################     
def create_logger(start_time, xml_file, logs_dir):

    try:
        suffix_index = xml_file.find(".xml")

        if suffix_index != -1:
            xml_file_prefix = xml_file[:suffix_index]
        else:
            xml_file_prefix - xml_file

        info_logfile_name = logs_dir + xml_file_prefix+ "-loader_info-" + start_time.strftime("%Y-%m-%d-%H%M%S") + ".log"
        error_logfile_name = logs_dir + xml_file_prefix+ "-loader_errors-"  + start_time.strftime("%Y-%m-%d-%H%M%S") + ".log"

        # Create a root logger
        global LOGGER 
        LOGGER = logging.getLogger()
        LOGGER.setLevel(logging.DEBUG)          # Capture everything; control output in handlers

        # console handler for deug level
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.INFO)
        console_formatter = logging.Formatter(
            "%(levelname)s: %(message)s"
        )
        console_handler.setFormatter(console_formatter)
        LOGGER.addHandler(console_handler)

        # File handler — WARNING and above, rotating at 1 MB with 3 backups
        info_file_handler = logging.handlers.RotatingFileHandler(
            info_logfile_name, maxBytes=1_000_000, backupCount=3, encoding="utf-8"
        )
        info_file_handler = logging.FileHandler(info_logfile_name, mode="a", encoding="utf-8")
        info_file_handler.setLevel(logging.INFO)
        file_formatter = logging.Formatter(
            "%(asctime)s | %(levelname)8s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        info_file_handler.setFormatter(file_formatter)
        LOGGER.addHandler(info_file_handler)

        # File handler — WARNING and above, rotating at 1 MB with 3 backups
        file_handler = logging.handlers.RotatingFileHandler(
            error_logfile_name, maxBytes=1_000_000, backupCount=3, encoding="utf-8"
        )
        file_handler = logging.FileHandler(error_logfile_name, mode="a", encoding="utf-8")
        file_handler.setLevel(logging.WARNING)
        file_formatter = logging.Formatter(
            "%(asctime)s | %(levelname)8s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        file_handler.setFormatter(file_formatter)
        LOGGER.addHandler(file_handler)

    except Exception as exc:
        LOGGER.error("create_logger(): Error creating logger: %e", err) 
        raise Exception(f"create_logger(): Error creating logger: {err}") from err 


#################################################################
# extracts the match metadata from the file name
################################################################# 
def get_file_metadata(xml_file_name) ->  MatchInfoRecord:

    delimitted_values = xml_file_name.split("_")

    if len(delimitted_values) < 7:
        raise Exception(f"get_file_metadata(): Not enough values extracted from file name {xml_file_name}")

    team_name = delimitted_values[0]
    opponent_team_name = delimitted_values[1]
    match_date = delimitted_values[2]
    league = delimitted_values[3] 
    is_home_team = delimitted_values[4]
    year = delimitted_values[5]
    season = delimitted_values[6][:-4]

    return MatchInfoRecord(team_name=team_name,opponent_team_name=opponent_team_name,season=season,year=year,match_date=match_date,is_home_team=is_home_team,league=league)

#################################################################
# validates the HUDL XML for a game
################################################################# 
def parse_xml( schema_file_name, xml_file_name, xml_dir) -> etree.ElementTree:

    # Load and parse the schema
    with open(xml_dir + schema_file_name, 'rb') as f:
        schema_root = etree.XML(f.read())
    schema = etree.XMLSchema(schema_root)

    #xml_doc = etree.parse(f)

    # Load and parse the XML
    with open(xml_dir + xml_file_name, 'rb') as f:
        xml_doc = etree.parse(f)

    # Validate XML against the schema
    if schema.validate(xml_doc):
        LOGGER.info("parse_xml() XML is Valid!")
    else:
        LOGGER.error("parse_xml() XML NOT VALID!!  File: %f  Schema: $s", xml_dir + xml_file_name, xml_dir + schema_file_name)
        for error in schema.error_log:
            LOGGER.error("parse_xml(): line %l Message: %m",error.line ,error.message)
        raise Exception(f"parse_xml() XML is NOT VALID!!  File: {xml_dir + xml_file_name}")

    return xml_doc

#################################################################
# creates a mysql database connection
#################################################################    
def get_db_connection(db_host, db_port, db_user, db_password, db_name) -> MySQLConnection:
    
    try:    
        # Create and return a MySQL connection using env-vars for creds.
        return mysql.connector.connect (
            host=db_host,
            port=db_port,
            user=db_user,
            password=db_password,
            database=db_name,       
            autocommit=False   
        )
    except mysql.connector.Error as err:
        LOGGER.error("get_db_connection(): Database connection error: %e", err) 
        raise Exception(f"get_db_connection(): Database connection error: {err}") from err 
 

#################################################################
# returns the team information for the team id provided
# if the team does not exist in the database 
#################################################################
def find_team_season_id(team_name, year, season, db_connection) -> int:

    try:
        team_season_id = -1

        #Connect to the database
        cursor = db_connection.cursor()

        query = " SELECT team_season_id from team_season WHERE team_name = %s AND season_year = %s AND season_time_of_year = %s; "

        cursor.execute(query, [team_name, year, season])
        query_result = cursor.fetchmany(2)

        if len(query_result) == 1:
            team_season_result = query_result[0] 
            team_season_id = team_season_result[0]
        if len(query_result) == 0:
            LOGGER.error("find_team_season_id(): Team Season not found in database for team: %s  year: %s  season: %s", team_name, year, season)
        #    raise NoResultError("Player not found in database: %e", player_name)
        if len(query_result) > 1:
            LOGGER.error("find_team_season_id(): Duplicate team season in database for team: %s  year: %s  season: %s", team_name, year, season)
            raise MultipleResultsError("find_team_season_id(): Duplicate team season in database for team: %s  year: %s  season: %s", team_name, year, season)

        #Commit changes and close cursor
        db_connection.commit()
        cursor.close()
        return team_season_id
   
    except mysql.connector.Error as err:
        LOGGER.error("find_team_season_id(): Database error finding team season: %s  year: %s  season: %s", team_name, year, season) 
        LOGGER.error("find_team_season_id(): Database error finding player: %e", err)  
        cursor.close()
        raise Exception(f"find_team_season_id(): Database error finding team season: {err}") from err 

#################################################################
# parses the hudle player text to pull out a PlayerRecord
# which allows the separation of player name, player number and team name
#################################################################
def parse_hudl_player_info(hudl_player_text, team_name) -> PlayerRecord:

    team_name_len = len(team_name)  

    code_elem_len = len(hudl_player_text)
    player_team_name = hudl_player_text[0:team_name_len]

    if player_team_name != team_name:
        LOGGER.info("parse_hudl_player_info() Skipping player info for: %s", hudl_player_text)  
        return -1

    player_info = hudl_player_text[team_name_len + 1: len(hudl_player_text)]

    if player_info == '#Goalkeeper':
        player_first_name = 'Goalkeeper'
        player_last_name = 'team_name' 
        player_num_text = 'GK'
    elif player_info == 'Unknown Player': 
        player_first_name = 'Unknown'
        player_last_name = team_name 
        player_num_text = ''        
    else:
        player_num_text = hudl_player_text[team_name_len + 2:team_name_len + 4]
        player_num_text_len = len(player_num_text)
        player_num_text = player_num_text.rstrip()

        player_name_start_pos = team_name_len + player_num_text_len + 2
        player_name = hudl_player_text[player_name_start_pos:code_elem_len]
        player_name = player_name.lstrip()
        player_name_split = player_name.strip().split(' ', 1)

        if player_name == "":
            player_first_name = 'Unknown'
            player_last_name = player_num_text
        elif len(player_name_split) != 2:
            LOGGER.info("parse_hudl_player_info() Player full name does not contain two strings. HUDL player text: %s", hudl_player_text)
            player_first_name = player_name
            player_last_name = ''
        else:
            player_first_name = player_name_split[0]
            player_last_name = player_name_split[1]

    return PlayerRecord(player_id=-1, player_first_name=player_first_name, player_last_name=player_last_name,player_num=player_num_text, team=player_team_name)

#################################################################
# creates the player and returns the player id generated from the database
################################################################# 
def insert_player(first_name, last_name, db_connection) -> int:
    try:

        #Connect to the database
        cursor = db_connection.cursor()

        query = """
            INSERT INTO player (first_name, last_name) VALUES (%s, %s)
        """
        data = (first_name, last_name)
        cursor.execute(query, data)
        player_id = cursor.lastrowid

        #Commit changes and close cursor
        db_connection.commit()
        cursor.close() 

        return player_id       

    except mysql.connector.Error as err:
        LOGGER.error("insert_player(): Database inserting into player table for player: %s %s ", first_name, last_name)  
        LOGGER.error("insert_player(): Database error: %e", err)  
        db_connection.rollback()
        cursor.close()
        raise Exception(f"insert_player(): Database inserting into player table for player  {first_name}  {last_name}: {err}") from err    
    
    insert_opponent_team_season(opponent_team_name ,year, season, db_connection)
#################################################################
# creates the opponent player and returns the player id generated from the database
################################################################# 
def insert_opponent_player(first_name, last_name, player_number,db_connection) -> int:
    try:

        if player_number == '':
            player_number = None

        #Connect to the database
        cursor = db_connection.cursor()

        query = """
            INSERT INTO opponent_player (first_name, last_name, player_number) VALUES (%s, %s, %s)
        """
        data = (first_name, last_name,player_number)
        cursor.execute(query, data)
        player_id = cursor.lastrowid

        #Commit changes and close cursor
        db_connection.commit()
        cursor.close() 

        return player_id       

    except mysql.connector.Error as err:
        LOGGER.error("insert_opponent_player(): Database inserting into player for player: %s %s ", first_name, last_name)  
        LOGGER.error("insert_opponent_player(): Database error: %e", err)  
        db_connection.rollback()
        cursor.close()
        raise Exception(f"insert_opponent_player(): Database inserting into match for player  {first_name}  {last_name}: {err}") from err    
        
#################################################################
# returns the player information for the player name provided
# and creates the player if they are not found
#################################################################
def find_player(first_name, last_name,db_connection) -> int:
    
    player_found = True
    player_id = -1

    try:
        #Connect to the database
        cursor = db_connection.cursor()

        query = " SELECT player_id from player WHERE first_name = %s AND last_name = %s; "

        cursor.execute(query, [first_name, last_name])
        query_result = cursor.fetchmany(2)

        if len(query_result) == 1:
            player_result = query_result[0] 
            player_id = player_result[0]
        if len(query_result) == 0:
            LOGGER.info("find_player(): Player not found in database inserting player into player database table: %s %s", first_name, last_name)
            player_id = insert_player(first_name, last_name, db_connection)
        if len(query_result) > 1:
            LOGGER.error("find_player(): Duplicate player in database: %s %s", first_name, last_name)
            raise MultipleResultsError("find_player(): Duplicate player in database: %s %s", first_name, last_name)

        #Commit changes and close cursor
        db_connection.commit()
        cursor.close()
        return player_id
   
    except mysql.connector.Error as err:
        LOGGER.error("find_player(): Database error finding player: %s %s", first_name, last_name)  
        LOGGER.error("find_player(): Database error finding player: %e", err)  
        cursor.close()
        raise Exception(f"find_player(): Database error finding player: {err}") from err     
 
#################################################################
# returns the opponent player information for the player name provided
# and creates the player if they are not found
#################################################################
def find_opponent_player(first_name, last_name, player_num, db_connection) -> int:
    
    player_found = True
    player_id = -1

    try:
        #Connect to the database
        cursor = db_connection.cursor()

        query = " SELECT opponent_player_id from opponent_player WHERE first_name = %s AND last_name = %s; "

        cursor.execute(query, [first_name, last_name])
        query_result = cursor.fetchmany(2)

        if len(query_result) == 1:
            player_result = query_result[0] 
            player_id = player_result[0]
        if len(query_result) == 0:
            LOGGER.info("find_opponent_player(): Player not found in database inserting opponent_player into player database table: %s %s", first_name, last_name)
            player_id = insert_opponent_player(first_name, last_name, player_num, db_connection)
        if len(query_result) > 1:
            LOGGER.error("find_opponent_player(): Duplicate player in database: %s %s", first_name, last_name)
            raise MultipleResultsError("find_opponent_player(): Duplicate opponent_player in database: %s %s", first_name, last_name)

        #Commit changes and close cursor
        db_connection.commit()
        cursor.close()
        return player_id
   
    except mysql.connector.Error as err:
        LOGGER.error("find_player(): Database error finding player: %s %s", first_name, last_name)  
        LOGGER.error("find_player(): Database error finding player: %e", err)  
        cursor.close()
        raise Exception(f"find_player(): Database error finding player: {err}") from err     
  
#################################################################
# creates the match and returns the match id generated from the database
################################################################# 
def insert_match(team_season_id, match_date, is_home_team, team_name, opponent_team_name, opponent_team_season_id, db_connection) -> int:
    try:

        date_format = "%Y-%m-%d"
        match_date_converted = datetime.strptime(match_date,date_format)     


        if is_home_team:
            home_team = team_name
            away_team = opponent_team_name
        else:
            home_team = opponent_team_name
            away_team = team_name
        #Connect to the database
        cursor = db_connection.cursor()

        query = """
            INSERT INTO soccer_match (match_date, team_season_id, home_team, away_team, opponent_team_season_id) VALUES (%s, %s, %s, %s, %s)
        """
        data = (match_date,team_season_id, team_name, away_team, opponent_team_season_id)
        cursor.execute(query, data)
        match_id = cursor.lastrowid

        #Commit changes and close cursor
        db_connection.commit()
        cursor.close() 

        return match_id       

    except mysql.connector.Error as err:
        LOGGER.error("insert_match(): Database inserting into match for team season id: %s", team_season_id)  
        LOGGER.error("insert_match(): Database error: %e", err)  
        db_connection.rollback()
        cursor.close()
        raise Exception(f"insert_match(): Database inserting into match for team season id: {err}") from err    

#################################################################
# creates record for each player in the match in the database
################################################################# 
def insert_match_players(match_id, player_array, db_connection):

    try:
        #Connect to the database
        cursor = db_connection.cursor()
        current_player_id = 0

        for player_id, player_record in player_array.items():
            if (player_record.player_id > 0) :
                # `player_id` is the dict key (redundant here but often handy),
                # `player_record` is the PlayerRecord instance.
                    query = """
                        INSERT INTO player_match (player_id, match_id)
                        VALUES (%s, %s)
                    """
                    current_player_id = player_record.player_id
                    data = (current_player_id, match_id)
                    cursor.execute(query, data)

        #Commit changes and close cursor
        db_connection.commit()
        cursor.close() 

    except mysql.connector.Error as err:
        LOGGER.error("insert_match_players(): Database error inserting player id: %s for match id: %s", current_player_id, match_id)  
        LOGGER.error("insert_match_players(): Error: %e", err)  
        db_connection.rollback()
        cursor.close()
        raise Exception(f"insert_match_players(): Database error inserting player id: {err}") from err
   

#################################################################
# creates record for each player in the match in the database
################################################################# 
def insert_opponent_match_players(match_id, player_array, db_connection):

    try:
        #Connect to the database
        cursor = db_connection.cursor()
        current_player_id = 0

        for player_id, player_record in player_array.items():
            if (player_record.player_id > 0) :
                # `player_id` is the dict key (redundant here but often handy),
                # `player_record` is the PlayerRecord instance.
                    query = """
                        INSERT INTO opponent_player_match (opponent_player_id, match_id, player_number)
                        VALUES (%s, %s, %s)
                    """
                    current_player_id = player_record.player_id
                    data = (player_record.player_id, match_id, player_record.player_num)
                    cursor.execute(query, data)

        #Commit changes and close cursor
        db_connection.commit()
        cursor.close() 

    except mysql.connector.Error as err:
        LOGGER.error("insert_opponent_match_players(): Database error inserting player id: %s for match id: %s", current_player_id, match_id)  
        LOGGER.error("insert_opponent_match_players(): Error: %e", err)  
        db_connection.rollback()
        cursor.close()
        raise Exception(f"insert_opponent_match_players(): Database error inserting player id: {err}") from err
    
#################################################################
# returns the player_id from the player_array passed in which is 
# player id from the database. The player_team_key is the team 
# name concatenated with the player name
#################################################################
def find_player_id_in_array(player_team_key, player_array):

    for player_key, player_array_record in player_array.items():   
        if (player_team_key == player_key):
            return player_array_record.player_id
        
    return -1    

#################################################################
# creates the player and returns the player id generated from the database
################################################################# 
def insert_opponent_team_season(opponent_team_name ,year, season, db_connection) -> int:
    try:

        #Connect to the database
        cursor = db_connection.cursor()

        query = """
            INSERT INTO opponent_team_season (opponent_team_name, season_year, season_time_of_year) VALUES (%s, %s, %s)
        """
        data = (opponent_team_name, year, season)
        cursor.execute(query, data)
        opponent_team_season_id = cursor.lastrowid

        #Commit changes and close cursor
        db_connection.commit()
        cursor.close() 

        return opponent_team_season_id       

    except mysql.connector.Error as err:
        LOGGER.error("insert_opponent_team_season(): Database inserting into opponent_team_season table for team: %s %s %s", opponent_team_name, year, season)  
        LOGGER.error("insert_opponent_team_season(): Database error: %e", err)  
        db_connection.rollback()
        cursor.close()
        raise Exception(f"insert_opponent_team_season(): Database inserting into opponent_team_season table for team:  {opponent_team_name}  {year}  {season}: {err}") from err    
    
    

#################################################################
# returns the opponent_team_season id if found otherwise
# it creates it if it is not found
#################################################################
def find_opponent_team_id(opponent_team_name ,year, season, db_connection) -> int:

    try:
        team_season_id = -1

        #Connect to the database
        cursor = db_connection.cursor()

        query = " SELECT opponent_team_season_id from opponent_team_season WHERE opponent_team_name = %s AND season_year = %s AND season_time_of_year = %s; "

        cursor.execute(query, [opponent_team_name, year, season])
        query_result = cursor.fetchmany(2)

        if len(query_result) == 1:
            team_season_result = query_result[0] 
            team_season_id = team_season_result[0]
        if len(query_result) == 0:
            team_season_id = insert_opponent_team_season(opponent_team_name ,year, season, db_connection)
        if len(query_result) > 1:
            LOGGER.error("find_opponent_team_id(): Duplicate team season in database for team: %s  year: %s  season: %s", opponent_team_name, year, season)
            raise MultipleResultsError("find_team_season_id(): Duplicate team season in database for team: %s  year: %s  season: %s", opponent_team_name, year, season)

        #Commit changes and close cursor
        db_connection.commit()
        cursor.close()
        return team_season_id
   
    except mysql.connector.Error as err:
        LOGGER.error("find_opponent_team_id(): Database error finding team season: %s  year: %s  season: %s", opponent_team_name, year, season) 
        LOGGER.error("find_opponent_team_id(): Database error finding player: %e", err)  
        cursor.close()
        raise Exception(f"find_opponent_team_id(): Database error finding team season: {err}") from err 


#################################################################
# loads the player  stats into the database
#################################################################
def insert_player_stats(match_id, player_stats_array, player_array, db_connection):
    try:

        #Connect to the database
        cursor = db_connection.cursor()

        # Insert each player into the players table
        for player_stat_key, player_stat_record in player_stats_array.items():

            player_team_key = player_stat_key.partition(":")[0]
            player_id = find_player_id_in_array(player_team_key, player_array)

            if (player_id > 0):

                query = """
                    INSERT INTO player_match_event (match_id, player_id, event_type, event_subtype, start_time, end_time, 
                    event_result, receiving_player_hudl_id, receiving_player_jersey, violation_event,
                    event_loc_x, event_loc_y, start_loc_x, start_loc_y, end_loc_x, end_loc_y)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """
                data = (match_id, player_id, player_stat_record.event_type, player_stat_record.event_sub_type, player_stat_record.start_time, player_stat_record.end_time, player_stat_record.event_result, player_stat_record.hudl_player_id,player_stat_record.player_jersey, player_stat_record.event_violation, player_stat_record.event_loc_x, player_stat_record.event_loc_y, player_stat_record.start_loc_x, player_stat_record.start_loc_y, player_stat_record.end_loc_x, player_stat_record.end_loc_y)
                cursor.execute(query, data)

        # Commit changes and close connection
        db_connection.commit()
        cursor.close()

    except mysql.connector.Error as err:
        LOGGER.error("insert_player_stats(): Database error inserting player stats: %e", err)  
        db_connection.rollback()
        cursor.close()
        raise Exception(f"insert_player_stats(): Database error inserting player stats: {err}") from err
   
#################################################################
# loads the opponent player stats into the database
#################################################################
def insert_opponent_player_stats(match_id, player_stats_array, player_array, db_connection):
    try:

        #Connect to the database
        cursor = db_connection.cursor()

        # Insert each player into the players table
        for player_stat_key, player_stat_record in player_stats_array.items():

            player_team_key = player_stat_key.partition(":")[0]
            player_id = find_player_id_in_array(player_team_key, player_array)

            if (player_id > 0):

                query = """
                    INSERT INTO opponent_player_match_event (match_id, opponent_player_id, event_type, event_subtype, start_time, end_time, 
                    event_result, receiving_player_hudl_id, receiving_player_jersey, violation_event,
                    event_loc_x, event_loc_y, start_loc_x, start_loc_y, end_loc_x, end_loc_y)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """
                data = (match_id, player_id, player_stat_record.event_type, player_stat_record.event_sub_type, player_stat_record.start_time, player_stat_record.end_time, player_stat_record.event_result, player_stat_record.hudl_player_id,player_stat_record.player_jersey, player_stat_record.event_violation, player_stat_record.event_loc_x, player_stat_record.event_loc_y, player_stat_record.start_loc_x, player_stat_record.start_loc_y, player_stat_record.end_loc_x, player_stat_record.end_loc_y)
                cursor.execute(query, data)

        # Commit changes and close connection
        db_connection.commit()
        cursor.close()

    except mysql.connector.Error as err:
        LOGGER.error("insert_opponent_player_stats(): Database error inserting player stats: %s", err)  
        db_connection.rollback()
        cursor.close()
        raise Exception(f"insert_opponent_player_stats(): Database error inserting player stats: {err}") from err
   

#################################################################
# reads the <row> elements and children from the xml file
# this elements contain player information
#################################################################
def read_player_elements(xml_doc, hudl_club_name, gk_first_name, gk_last_name, db_connection, opponent_team_name):

    #constants for non player row elements
    start_of_period = 'Start of Period'
    team_shots = hudl_club_name + ' Shots'
    team_crosses = hudl_club_name + ' Crosses'
    team_goal_keeper = hudl_club_name + ' #Goalkeeper'
    team_unknown_player = hudl_club_name + ' Unknown Player'
    player_array = {}

    # Access root element
    root = xml_doc.getroot()

    # Iterate through each <row> element
    for row in root.findall(".//row"):

        # Get <code> element
        code_elem = row.find("code")
        
        # test for null or empty
        if code_elem is not None and code_elem.text:
            code_elem_text = code_elem.text

            # initialize values
            player_name = ''
            player_num_text = ''

            # only process play row elements not other elements
            if code_elem_text != start_of_period and  code_elem_text != team_shots and code_elem_text != team_crosses:

                team_row_element = code_elem_text.find(hudl_club_name)

                if team_row_element != -1:

                    if code_elem_text == team_goal_keeper:
                        player_num_text = 'GK'

                        # if the team is the opponent find them in the opponent player table
                        if hudl_club_name == opponent_team_name:
                            player_num_text = None
                            player_id = find_opponent_player('GK', hudl_club_name, player_num_text, db_connection)
                        else:
                            player_id = find_player(gk_first_name, gk_last_name, db_connection)

                        player_data = PlayerRecord(player_id,player_first_name=gk_first_name, player_last_name=gk_last_name, player_num=player_num_text, team=hudl_club_name)

                    elif code_elem_text == team_unknown_player:

                        # if the team is the opponent find them in the opponent player table                        
                        if hudl_club_name == opponent_team_name: 
                            player_num_text = None 
                            player_id =  find_opponent_player('Unknown', hudl_club_name, player_num_text, db_connection) 
                        else:
                            player_id = find_player('Unknown', hudl_club_name, db_connection)  
                            player_num_text = 'Unknown'      

                        player_data = PlayerRecord(player_id,player_first_name='Unknown', player_last_name=hudl_club_name, player_num=player_num_text, team=hudl_club_name)   

                    else:
                        player_data = parse_hudl_player_info(code_elem_text, hudl_club_name)

                        # if the team is the opponent find them in the opponent player table                        
                        if hudl_club_name == opponent_team_name:                         
                            player_id = find_opponent_player(player_data.player_num, opponent_team_name, player_data.player_num, db_connection)
                        else:
                            player_id = find_player(player_data.player_first_name, player_data.player_last_name, db_connection)                                  
                        player_data.player_id = player_id
                    
                    player_array[code_elem_text] = player_data   

    return player_array

#################################################################
# reads the <element> elements and children from the xml file
#################################################################
def read_stats_elements(xml_doc, player_array, hudl_club_name):

    player_stats_array = {}
    # Access root element
    root = xml_doc.getroot()

    # Iterate through each <instance> element
    for instance in root.findall(".//instance"):

        # Get <id> 
        id_elem = instance.find("ID")

        code_value = None
        event_id_text = None       
        code_elem = instance.find("code")
        event_type_text = None
        event_sub_type_text = None
        event_result = None
        hudl_player_id = None
        stat_team_name = None
        player_jersey = 0
        start_time: decimal.Decimal = 0
        end_time: decimal.Decimal = 0
        event_loc_x: decimal.Decimal = 0
        event_loc_y: decimal.Decimal = 0                
        end_loc_y: decimal.Decimal = 0
        start_loc_x: decimal.Decimal = 0
        start_loc_y: decimal.Decimal = 0
        end_loc_x: decimal.Decimal = 0
        penalty_shootout = None
        event_violation: int = 0
        stat_cntr = 1        

        # Get <code>
        if code_elem is not None and code_elem.text != "":
            
            code_value = code_elem.text.strip()
            event_id_text = id_elem.text

            team_shots_stat_literal = hudl_club_name +" Shots"
            team_crosses_stat_literal = hudl_club_name +" Crosses"

            if (code_value == "Start of Period" or code_value == team_shots_stat_literal or code_value == team_crosses_stat_literal):
                LOGGER.info("read_stats_elements() Skipping: %s", code_value)
            else:
                start_elem = instance.find("start")
                end_elem = instance.find("end")
                start_time = start_elem.text
                end_time = end_elem.text     

                # Get <label> and its children <group> and <text>
                for label_elem in instance.findall(".//label"):
                    if label_elem is not None:
                        group_elem = label_elem.find("group")
                        text_elem = label_elem.find("text")

                        if group_elem is not None and group_elem.text:
                            group_elem_text = group_elem.text

                            match group_elem_text:
                                # type and subtypes
                                case "type":
                                    event_type_text = text_elem.text    
                                case "setPieceSubType":
                                    event_sub_type_text = text_elem.text    
                                case "goalkeepingType":
                                    event_sub_type_text = text_elem.text
                                case "foulCard":
                                    event_sub_type_text = text_elem.text 
                                case "isPenaltyShootout":
                                    penalty_shootout = text_elem.text 
                                    if penalty_shootout is not None and penalty_shootout == "true":
                                        event_sub_type_text = "penalty shootout"                                          
                                case "setPieceType":
                                    event_sub_type_text = text_elem.text  
                                case "setPieceViolation":
                                    event_violation = 1                                          

                                # results
                                case "setPieceResult":
                                    event_result = text_elem.text    
                                case "shotResult":
                                    event_result = text_elem.text  
                                case "crossResult":
                                    event_result = text_elem.text   
                                case "goalkeepingResult":
                                    event_result = text_elem.text                                                                                                                                                                                    
                                case "passResult":
                                    event_result = text_elem.text   

                                # player and team
                                case "fouledPlayerUserId":
                                    hudl_player_id = text_elem.text  
                                case "fouledPlayerJersey":
                                    player_jersey = text_elem.text  
                                case "fouledTeam":
                                    stat_team_name = text_elem.text  
                                case "fouledPlayerUserId":
                                    hudl_player_id = text_elem.text  
                                case "receivingPlayerJersey":
                                    player_jersey = text_elem.text 
                                case "receivingPlayerUserId":
                                    hudl_player_id = text_elem.text   
                                case "receivingPlayerUnknown":
                                    hudl_player_id = None       
                                case "fouledPlayerUnknown":
                                    hudl_player_id = None                                                                       
                                                                
                                # location variables
                                case "foulLocationX":
                                    event_loc_x = text_elem.text                                      
                                case "foulLocationY":
                                    event_loc_y = text_elem.text                                  
                                case "shotLocationX":
                                    event_loc_x = text_elem.text                                      
                                case "shotLocationY":
                                    event_loc_y = text_elem.text     
                                case "offsideLocationX":
                                    event_loc_x = text_elem.text                                      
                                case "offsideLocationY":
                                    event_loc_y = text_elem.text     

                                # start location variables    
                                case "passLocationStartX":
                                    start_loc_x = text_elem.text                                                                      
                                case "passLocationStartY":
                                    start_loc_y = text_elem.text  
                                case "setPieceLocationStartX":
                                    start_loc_x = text_elem.text   
                                case "setPieceLocationStartY":
                                    start_loc_y = text_elem.text    
                                case "crossLocationStartX":
                                    start_loc_x = text_elem.text   
                                case "crossLocationStartY":
                                    start_loc_y = text_elem.text
                                case "goalkeepingLocationStartX":
                                    start_loc_x = text_elem.text   
                                case "goalkeepingLocationStartY":
                                    start_loc_y = text_elem.text   

                                # end location variables                                                                                                      
                                case "passLocationEndX":
                                    end_loc_x = text_elem.text                                      
                                case "passLocationEndY":
                                    end_loc_y = text_elem.text   
                                case "setPieceLocationEndX":
                                    end_loc_x = text_elem.text   
                                case "setPieceLocationEndY":
                                    end_loc_y = text_elem.text   
                                case "crossLocationEndX":
                                    end_loc_x = text_elem.text   
                                case "crossLocationEndY":
                                    end_loc_y = text_elem.text   
                                case "goalkeepingLocationEndX":
                                    end_loc_x = text_elem.text   
                                case "goalkeepingLocationEndY":
                                    end_loc_y = text_elem.text                                         

                    else:
                        LOGGER.info("Label: N/A")
                
                player_data = parse_hudl_player_info(code_value, hudl_club_name)

                if player_data != -1:
                    player_stat = PlayerStatRecord(player_first_name = player_data.player_first_name, player_last_name = player_data.player_last_name,player_num = player_data.player_num, team_id = -1, event_id = event_id_text, event_type = event_type_text, event_sub_type = event_sub_type_text, start_time = start_time, end_time = end_time, event_loc_x = event_loc_x, event_loc_y = event_loc_y, start_loc_x = start_loc_x, start_loc_y = start_loc_y, end_loc_x = end_loc_x, end_loc_y = end_loc_y, event_result = event_result, hudl_player_id = hudl_player_id, player_jersey = player_jersey,  stat_team_name = stat_team_name, event_violation = event_violation)
                    player_stats_array_key = code_value + ":" + event_id_text
                    player_stats_array[player_stats_array_key] = player_stat

        else:
            LOGGER.info("read_stats_elements(): Code not found or empty in XML.")       

    return player_stats_array

#################################################################
# This python script reads an XML file from HUDL which contains
# soccer match data
#################################################################
def main ():

    try:
        start_time = datetime.now()

        # VALIDATE ARGUMENTS
        args = validate_args()

        # GET MATCH DATA FROM FILENAME
        file_metadata = get_file_metadata(args.xmlfile)

        # CREATE LOGGER 
        create_logger(start_time, args.xmlfile, args.logdir)

        # PARSE XML
        xml_doc = parse_xml(args.xmlschema, args.xmlfile, args.xmldir)

        # GET DATABASE CONNECTION
        db_connection = get_db_connection(args.db_host, args.db_port, args.db_user, args.db_password, args.db_name)

        # GET PLAYERS 
        player_array = read_player_elements(xml_doc, args.hudl_clubname, args.goalkeeper_first_name, file_metadata.team_name, db_connection, file_metadata.opponent_team_name)

        # GET OPPONENT PLAYERS 
        opponent_player_array = read_player_elements(xml_doc, file_metadata.opponent_team_name, args.goalkeeper_first_name, file_metadata.opponent_team_name, db_connection, file_metadata.opponent_team_name)

        # GET PLAYER STATS FROM XML
        player_stats_array = read_stats_elements(xml_doc, player_array, args.hudl_clubname)  

        # GET OPPONENT PLAYER STATS FROM XML
        opponent_player_stats_array = read_stats_elements(xml_doc, player_array, file_metadata.opponent_team_name)          

        team_season_id = find_team_season_id(file_metadata.team_name, file_metadata.year, file_metadata.season, db_connection)

        opponent_team_season_id = find_opponent_team_id(file_metadata.opponent_team_name, file_metadata.year, file_metadata.season, db_connection)

        # CREATE SOCCER MATCH
        match_id = insert_match(team_season_id, file_metadata.match_date, file_metadata.is_home_team, file_metadata.team_name, file_metadata.opponent_team_name, opponent_team_season_id, db_connection) 

        # CREATE PLAYER MATCH ENTRIES
        insert_match_players(match_id, player_array, db_connection)

        # CREATE OPPONENT PLAYER MATCH ENTRIES
        insert_opponent_match_players(match_id, opponent_player_array, db_connection)        

        # LOAD PLAYER STATS INTO THE DATABASE
        insert_player_stats(match_id, player_stats_array, player_array, db_connection)

        # LOAD OPPOENT PLAYER STATS INTO THE DATABASE
        insert_opponent_player_stats(match_id, opponent_player_stats_array, opponent_player_array, db_connection)        

        # CLEANUP AFTER THIS
        end_time = datetime.now()
        processing_time = end_time - start_time

        LOGGER.info("END OF Processing")

        LOGGER.info("   start time:             %s", start_time)
        LOGGER.info("   end time:               %s", end_time) 
        LOGGER.info("   processing time (secs): %s", processing_time.seconds)

    except Exception as exc:
        # Fallback for any unexpected Python-side failures
        LOGGER.error("Critical Error, exiting script: %e", exc)

    finally:
        # Always close the connection if it exists
        if db_connection and db_connection.is_connected():
            db_connection.close()

        # Always attempt to close the logging files
        for handler in LOGGER.handlers:
            if isinstance(handler, logging.FileHandler):
                handler.close


if __name__ == "__main__":
    main()