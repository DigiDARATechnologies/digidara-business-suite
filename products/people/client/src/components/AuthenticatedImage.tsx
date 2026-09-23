import { useEffect, useState, type ImgHTMLAttributes } from "react";
import { AvatarImage } from "@/components/ui/avatar";
import { fetchWithAuth } from "@/lib/fetch-with-auth";

type Props = ImgHTMLAttributes<HTMLImageElement> & { avatar?: boolean };
export function AuthenticatedImage({ src, avatar = false, ...props }: Props) {
    const [image, setImage] = useState<{ source: string; url: string }>();
    useEffect(() => {
        if (!src || !src.startsWith("/api/employees/profile-pictures/")) return;
        const controller = new AbortController();
        let objectUrl: string | undefined;
        fetchWithAuth(src, { signal: controller.signal }).then(async response => {
            if (!response.ok) return;
            const blob = await response.blob();
            if (controller.signal.aborted) return;
            objectUrl = URL.createObjectURL(blob);
            setImage({ source: src, url: objectUrl });
        }).catch(() => {});
        return () => { controller.abort(); if (objectUrl) URL.revokeObjectURL(objectUrl); };
    }, [src]);
    const url = image && image.source === src ? image.url : undefined;
    if (avatar) return <AvatarImage {...props} src={url} />;
    return url ? <img {...props} src={url} /> : null;
}
