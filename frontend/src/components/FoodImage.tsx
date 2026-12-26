interface FoodImageProps {
  src: string;
  alt: string;
  className?: string;
  eager?: boolean;
}

/**
 * Renders an optimized WebP image with original JPEG fallback,
 * explicit 1200x896 intrinsic dimensions (prevents CLS), and lazy loading by default.
 */
export function FoodImage({ src, alt, className = "", eager = false }: FoodImageProps) {
  const webpSrc = src.endsWith(".jpg") ? src.slice(0, -4) + ".webp" : src;
  return (
    <picture>
      {webpSrc !== src && <source srcSet={webpSrc} type="image/webp" />}
      <img
        src={src}
        alt={alt}
        width={1200}
        height={896}
        loading={eager ? "eager" : "lazy"}
        decoding="async"
        className={className}
      />
    </picture>
  );
}
