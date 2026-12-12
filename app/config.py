import os


def database_path():
    return os.getenv("SPLITBILL_DB", "splitbill.db")


def currency_label():
    return os.getenv("SPLITBILL_CURRENCY", "Rs")
