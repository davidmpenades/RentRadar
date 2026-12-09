const TILES = [1, 2, 3, 4, 5, 6, 7, 8];

// Decorativa: el CSS la coloca como franja o como rejilla y la ancla al ancestro con position relative
export function PhotoCollage() {
  return (
    <div aria-hidden="true" className="home-collage">
      {TILES.map((tile) => (
        <div key={tile} className={`home-tile home-tile-${tile}`} />
      ))}
    </div>
  );
}
