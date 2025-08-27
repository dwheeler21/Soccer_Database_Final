from lxml import etree
# Paths to your files
xsd_path = "hudl-schema.xsd"
xml_path = "06-07 v Kics - Hudl-valid.xml"
error_log_path = "validation_errors.txt"


# Parse the schema
with open(xsd_path, 'rb') as schema_file:
    schema_doc = etree.parse(schema_file)
    schema = etree.XMLSchema(schema_doc)

# Parse the XML
with open(xml_path, 'rb') as xml_file:
    xml_doc = etree.parse(xml_file)

# Validate the XML against the schema
is_valid = schema.validate(xml_doc)

if is_valid:
    print("XML is valid.")
else:
    # Collect validation errors
    log = schema.error_log
    print("XML is invalid. Errors:")
    with open(error_log_path, 'w') as log_file:
        for error in log:
            error_message = f"Line {error.line}: {error.message}"
            print(error_message)
            log_file.write(error_message + '\n')

