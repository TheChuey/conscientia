/**
 * Finds a way for each arrow: straight lines with square corners that go around the boxes and don't lie on each other.
 *
 * Every arrow gets a list of possible ways. The one with the lowest cost is taken, the simplest arrows first.
 */

const LANE = 26 // the distance between two arrows that run side by side
const LANES = 8
const CORNER = 8

const COST = {box: 2000, overlap: 600, crossing: 60, corner: 25, length: 0.3}

const range = (count, from=0) => Array.from({length: count}, (_, index) => index + from)

const segmentsOf = (points) => points.slice(1).map((point, index) => [points[index], point])

const spanOf = ([a, b], axis) => [Math.min(a[axis], b[axis]), Math.max(a[axis], b[axis])]

const meets = ([from, to], [start, end], margin=0) => from < end + margin && to > start - margin

const isFlat = ([a, b]) => Math.abs(a.y - b.y) < 0.5

function hitsBox(segment, {x, y, width, height}, margin=8){
    return meets(spanOf(segment, "x"), [x - width / 2, x + width / 2], margin) && 
            meets(spanOf(segment, "y"), [y - height / 2, y + height / 2], margin)
}

function overlaps(one, other){
    if (isFlat(one) !== isFlat(other)) return false
    const [along, across] = isFlat(one) ? ["x", "y"] : ["y", "x"]
    return Math.abs(one[0][across] - other[0][across]) < 10 && meets(spanOf(one, along), spanOf(other, along))
}

const crosses = (one, other) => isFlat(one) !== isFlat(other) && 
    meets(spanOf(one, "x"), spanOf(other, "x")) && meets(spanOf(one, "y"), spanOf(other, "y"))

/**
 * drops the points that don't turn the line
 */
const simplify = (points) => points.filter((point, index) => {
    const before = points[index - 1], after = points[index + 1]
    if (!before || !after) return true
    const same = (axis) => Math.abs(before[axis] - point[axis]) < 0.5 && Math.abs(after[axis] - point[axis]) < 0.5
    return !same("x") && !same("y")
})

/**
 * @returns {{x: number, y: number}[][]} - the possible ways from one box to another
 */
function waysBetween(from, to, boxes, height){
    const ways = []
    const side = to.x >= from.x ? 1 : -1
    const ports = (box) => [0, -1, 1].map(step => box.x + step * box.width * 0.28)

    // out of the side that faces the other box and into the side that faces back
    const start = {x: from.x + side * from.width / 2, y: from.y}
    const end = {x: to.x - side * to.width / 2, y: to.y}
    if (side * (end.x - start.x) > 16)
        [0.5, 0.25, 0.75].forEach(part => {
            // two boxes almost in line are joined by one straight line
            const y = Math.abs(end.y - start.y) < 16 ? end.y : start.y
            const x = start.x + part * (end.x - start.x)
            ways.push([{x: start.x, y}, {x, y}, {x, y: end.y}, end])
        })

    // out of the top or bottom and into the facing side of the other box, with no, one or two corners
    const down = to.y >= from.y ? 1 : -1
    const leave = from.y + down * from.height / 2
    const arrive = to.y - down * to.height / 2
    if (down * (arrive - leave) > 16)
        ports(from).forEach(x => {
            ports(to).forEach(endX => [0.5, 0.3, 0.7].forEach(part => {
                const y = leave + part * (arrive - leave)
                ways.push([{x, y: leave}, {x, y}, {x: endX, y}, {x: endX, y: arrive}])
            }))
        })
    if (down * (to.y - leave) > 16 && Math.abs(end.x - from.x) > 16)
        ports(from).forEach(x => ways.push([{x, y: leave}, {x, y: to.y}, end]))
    if (down * (arrive - from.y) > 16 && Math.abs(to.x - start.x) > 16)
        ports(to).forEach(x => ways.push([start, {x, y: from.y}, {x, y: arrive}]))

    // over or under the boxes, each arrow in a lane of its own
    const left = Math.min(from.x, to.x), right = Math.max(from.x, to.x)
    const between = boxes.filter(({x, width}) => x + width / 2 > left && x - width / 2 < right)
    for (const way of [-1, 1]) {
        // clear of every box between the two, or only of the two themselves
        const edges = [between, [from, to]].map(group => 
            way * Math.max(...group.map(box => way * box.y + box.height / 2)))
        const lanes = [...new Set(edges.flatMap(edge => range(LANES, 1).map(lane => edge + way * lane * LANE)))]
        for (const y of lanes.filter(lane => lane > 8 && lane < height - 8))
            for (const x of ports(from))
                for (const endX of ports(to))
                    ways.push([{x, y: from.y + way * from.height / 2}, {x, y}, {x: endX, y}, {x: endX, y: to.y + way * to.height / 2}])
    }

    return ways.map(simplify)
}

/**
 * @param {number[]} ends - the places of the two boxes the arrow joins, which it may touch
 */
function costOf(points, boxes, ends, taken){
    const segments = segmentsOf(points)
    let cost = (points.length - 2) * COST.corner
    segments.forEach((segment, index) => {
        cost += (Math.abs(segment[1].x - segment[0].x) + Math.abs(segment[1].y - segment[0].y)) * COST.length
        boxes.forEach((box, at) => {
            // the first and the last line touch the edge of their own box
            const own = (at === ends[0] && index === 0) || (at === ends[1] && index === segments.length - 1)
            if (hitsBox(segment, box, own ? -2 : 8)) cost += COST.box
        })
        taken.forEach(other => {
            if (overlaps(segment, other)) cost += COST.overlap
            else if (crosses(segment, other)) cost += COST.crossing
        })
    })
    return cost
}

/**
 * @returns {string} - the line as an SVG path with rounded corners
 */
function toPath(points){
    const [first, ...rest] = points
    return rest.reduce((path, point, index) => {
        const next = rest[index + 1]
        if (!next) return `${path} L ${point.x} ${point.y}`
        const before = points[index]
        const toward = (other) => {
            const length = Math.hypot(other.x - point.x, other.y - point.y)
            const step = Math.min(CORNER, length / 2) / length
            return `${point.x + (other.x - point.x) * step} ${point.y + (other.y - point.y) * step}`
        }
        return `${path} L ${toward(before)} Q ${point.x} ${point.y} ${toward(next)}`
    }, `M ${first.x} ${first.y}`)
}

/**
 * the place on the line where a label covers the least
 * @param {object[]} ends - the two boxes the line joins
 */
function placeLabel(points, label, boxes, labels, taken, ends){
    // a line between two boxes has room for its label above them, any other line right above itself
    const top = Math.min(...ends.map(box => box.y - box.height / 2))
    const aboveOf = (y) => ends.some(box => Math.abs(box.y - y) < box.height / 2) ? top - 16 : y - 24

    const options = segmentsOf(points).flatMap(segment => [0.5, 0.35, 0.65, 0.2, 0.8].flatMap(part => {
        const x = segment[0].x + part * (segment[1].x - segment[0].x)
        const y = segment[0].y + part * (segment[1].y - segment[0].y)
        const length = Math.hypot(segment[1].x - segment[0].x, segment[1].y - segment[0].y)
        // on the line, or above a line that is too short for it
        return [{x, y, off: 0, length}, ...(isFlat(segment) ? [{x, y: aboveOf(y), off: 1, length}, {x, y: aboveOf(y) - 28, off: 2, length}] : [])]
    }))
    const covers = (at, box, margin) => meets([at.x - label.width / 2, at.x + label.width / 2], [box.x - box.width / 2, box.x + box.width / 2], margin) &&
        meets([at.y - label.height / 2, at.y + label.height / 2], [box.y - box.height / 2, box.y + box.height / 2], margin)
    const cost = (at) => boxes.filter(box => covers(at, box, 2)).length * 1000 + labels.filter(box => covers(at, box, 4)).length * 1000 +
        taken.filter(segment => hitsBox(segment, {...at, ...label}, 0)).length * 30 + at.off * 150 - at.length * 0.2
    return options.reduce((best, option) => cost(option) < cost(best) ? option : best)
}

/**
 * @param {{from: string, to: string, labelWidth: number}[]} arrows
 * @param {Object<string, {x: number, y: number, width: number, height: number}>} boxes - by id, x and y are the middle
 * @param {number} height - the height of the drawing
 * @param {{x: number, y: number, width: number, height: number}[]} obstacles - other things to stay clear of
 * @returns {Map<string, {path: string, label: {x: number, y: number}}>} - by "from to". An arrow from a box to itself has none.
 */
export function routeArrows(arrows, boxes, height, obstacles=[]){
    const ids = Object.keys(boxes)
    const all = [...Object.values(boxes), ...obstacles]
    // neighbours in one row or column come first, so nothing takes their straight line
    const order = ({from, to}) => {
        const across = Math.abs(boxes[from].x - boxes[to].x), down = Math.abs(boxes[from].y - boxes[to].y)
        return across + down + (Math.min(across, down) < 16 ? 0 : 10000)
    }

    const taken = []
    const lines = arrows.filter(({from, to}) => from !== to).sort((a, b) => order(a) - order(b)).map(arrow => {
        const {from, to} = arrow
        const ends = [ids.indexOf(from), ids.indexOf(to)]
        const [points] = waysBetween(boxes[from], boxes[to], all, height)
            .map(way => [way, costOf(way, all, ends, taken)])
            .reduce((best, way) => way[1] < best[1] ? way : best)
        taken.push(...segmentsOf(points))
        return {arrow, points}
    })

    const labels = []
    return new Map(lines.map(({arrow, points}) => {
        const own = segmentsOf(points)
        const size = {width: arrow.labelWidth, height: 22}
        const {x, y} = placeLabel(points, size, all, labels, taken.filter(segment => 
            !own.some(([a, b]) => a === segment[0] && b === segment[1])), [boxes[arrow.from], boxes[arrow.to]])
        labels.push({x, y, ...size})
        return [`${arrow.from} ${arrow.to}`, {path: toPath(points), label: {x, y}}]
    }))
}
