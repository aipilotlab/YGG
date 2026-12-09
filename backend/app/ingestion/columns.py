COLUMN_MAP: dict[str, str] = {
    "Agencies Country": "agency_country",
    "AgencyID": "agency_id",
    "Agency": "agency_name",
    "CreateDate": "create_date",
    "Status": "status",
    "EndSupplierGroupName": "supplier_group",
    "Company": "company",
    "Business Nature Group": "business_nature",
    "BookingsID": "bookings_id",
    "Supplier": "supplier",
    "Agency City": "agency_city",
    "SalesManager": "sales_manager",
    "Pax Nationality": "nationality",
    "EndSupplierClassification": "supplier_classification",
    "Hotel_Country": "hotel_country",
    "Hotel City": "hotel_city",
    "Hotel ID": "hotel_id",
    "Hotel Name": "hotel_name",
    "Stars": "stars",
    "Previous Turnover": "prev_turnover",
    "Current Turnover": "curr_turnover",
    "Previous Revenue": "prev_revenue",
    "Current Revenue": "curr_revenue",
    "Previous % CXL": "prev_cxl_pct",
    "Current % CXL": "curr_cxl_pct",
    "Previous RoomNight": "prev_room_nights",
    "Current RoomNight": "curr_room_nights",
    "Previous MU": "prev_mu",
    "Current MU": "curr_mu",
}

REQUIRED_COLUMNS = tuple(COLUMN_MAP)
MONEY_FIELDS = ("prev_turnover", "curr_turnover", "prev_revenue", "curr_revenue")
PERCENT_FIELDS = ("prev_cxl_pct", "curr_cxl_pct", "prev_mu", "curr_mu")
ROOM_NIGHT_FIELDS = ("prev_room_nights", "curr_room_nights")
TEXT_FIELDS = (
    "agency_country",
    "agency_id",
    "agency_name",
    "supplier_group",
    "company",
    "business_nature",
    "supplier",
    "agency_city",
    "sales_manager",
    "supplier_classification",
    "hotel_country",
    "hotel_city",
    "hotel_id",
    "hotel_name",
)
VALID_STATUSES = {
    "VOUCHER ISSUED",
    "CANCELLED",
    "CANCELLED WITH PENALTY CHARGES",
}
