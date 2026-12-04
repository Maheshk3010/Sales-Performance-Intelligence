"""Run the whole project: download → ETL (star schema) → analysis → SQL warehouse check → Excel → charts."""

import analysis
import build_excel
import download_data
import etl
import make_charts
import sql_warehouse

if __name__ == "__main__":
    download_data.main()
    etl.main()
    analysis.main()
    sql_warehouse.main()
    build_excel.main()
    make_charts.main()
    print("Done. Open output/Sales_Delivery_Performance.xlsx; Power BI tables are in output/model/")
