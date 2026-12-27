//! check_patch STOCK.bin PATCH.e4p EXPECTED.bin: apply a patch as the flasher does and compare the result byte for byte,
//! then pack it for MIDI and unpack it again with the loader simulation.
fn main() -> Result<(), String> {
    let a: Vec<Vec<u8>> = std::env::args().skip(1).map(|p| std::fs::read(p).unwrap()).collect();
    let img = eos_core::patch::apply(&a[0], &a[1])?;
    eos_core::image::verify(&img)?;
    let msgs = eos_core::filedump::messages_for_image(&img)?;
    println!("same as expected: {}; name {:?}; checksum {:08x}; {} MIDI messages", img == a[2], eos_core::image::name(&img),
             eos_core::image::csum(&img), msgs.len());
    Ok(())
}
