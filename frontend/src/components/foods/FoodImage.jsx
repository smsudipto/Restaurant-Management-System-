import { useEffect, useState } from "react";
import fallbackImage from "../../assets/food-placeholder.svg";
import { foodImageUrl } from "./foodUtils.js";

export default function FoodImage({ image, name, className = "" }) {
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    setFailed(false);
  }, [image]);

  return (
    <img
      className={className}
      src={failed || !image ? fallbackImage : foodImageUrl(image)}
      alt={name ? `${name} food photograph` : "Food photograph"}
      loading="lazy"
      onError={() => setFailed(true)}
    />
  );
}
