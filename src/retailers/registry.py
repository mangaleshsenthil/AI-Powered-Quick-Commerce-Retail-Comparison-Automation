from src.retailers.bigbasket import BigBasketAdapter
from src.retailers.blinkit import BlinkitAdapter
from src.retailers.dmart import DMartAdapter
from src.retailers.zepto import ZeptoAdapter

RETAILER_ADAPTERS = {
    "Blinkit": BlinkitAdapter,
    "BigBasket": BigBasketAdapter,
    "DMart": DMartAdapter,
    "Zepto": ZeptoAdapter,
}

def build_adapter(retailer_name: str):
    adapter_cls = RETAILER_ADAPTERS.get(retailer_name)
    if adapter_cls is None:
        raise ValueError(f"Unsupported retailer: {retailer_name}")
    return adapter_cls()
