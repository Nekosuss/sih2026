import { useEffect, useState } from "react";
import { fetchCommodities, type CommodityMeta } from "../services/api";

const FALLBACK: CommodityMeta[] = [
  { key: "onion", label: "Onion", unit: "₹/kg" },
  { key: "tur", label: "Tur (Arhar)", unit: "₹/kg" },
  { key: "potato", label: "Potato", unit: "₹/kg" },
  { key: "gram", label: "Gram (Chana)", unit: "₹/kg" },
];

export function useCommodities() {
  const [commodities, setCommodities] = useState<CommodityMeta[]>(FALLBACK);

  useEffect(() => {
    let cancelled = false;
    fetchCommodities()
      .then((data) => {
        if (!cancelled && data.length) setCommodities(data);
      })
      .catch(() => {
        // keep the fallback list so tabs still render if the API is briefly unreachable
      });
    return () => {
      cancelled = true;
    };
  }, []);

  return commodities;
}
