
const ImageFileExtensions = ["png", "gif", "jpg", "jpeg", "webp"]
const VideoFileExtensions = ["mp4", "webm", "m4v", "webm"]

export function getFileType(file){

    if (file.type?.startsWith("image") || ImageFileExtensions.includes(file.name.split(".").at(-1))){
        return "image"
    }else if (file.type?.startsWith("video") || VideoFileExtensions.includes(file.name.split(".").at(-1))){
        return "video"
    }else if(file.type?.startsWith("audio")){
        return "audio"
    }

    return "others"

}


/**
 * @param {string | Blob} data
 * @returns {Promise<string>}
 */
export const toBase64 = (data) => new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(reader.result.split(",")[1] || "")
    reader.onerror = () => reject(new Error("A file of the design could not be read."))
    reader.readAsDataURL(new Blob([data]))
})

/**
 * @param {string} text
 * @returns {Uint8Array}
 */
export const fromBase64 = (text) => Uint8Array.from(atob(text), (char) => char.charCodeAt(0))
