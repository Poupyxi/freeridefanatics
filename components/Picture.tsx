import type { ImageSet } from "@/lib/images";

interface Props {
  image: ImageSet;
  alt: string;
  sizes?: string;
  priority?: boolean;
  /** Classe de l'<img> (le CSS d'origine cible .bb-photo pour l'animation du cadre). */
  className?: string;
}

/** <picture> WebP + repli JPG. Pur (utilisable côté client) : le srcSet vient de lib/images. */
export default function Picture({ image, alt, sizes = "(max-width: 520px) 100vw, 480px", priority, className }: Props) {
  return (
    <picture style={{ display: "contents" }}>
      {image.srcSet && <source type="image/webp" srcSet={image.srcSet} sizes={sizes} />}
      <img
        className={className}
        src={image.src}
        alt={alt}
        width={image.width}
        height={image.height}
        loading={priority ? "eager" : "lazy"}
        fetchPriority={priority ? "high" : undefined}
        decoding="async"
      />
    </picture>
  );
}
