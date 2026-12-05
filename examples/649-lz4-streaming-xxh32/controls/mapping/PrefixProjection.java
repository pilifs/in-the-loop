import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import jdk.internal.org.objectweb.asm.ClassReader;
import jdk.internal.org.objectweb.asm.ClassWriter;
import jdk.internal.org.objectweb.asm.Opcodes;
import jdk.internal.org.objectweb.asm.tree.*;

/** Select the locals by their actual uses in the unmodified caller, then expose only the decoding prefix. */
public final class PrefixProjection implements Opcodes {
    private static AbstractInsnNode prev(AbstractInsnNode at) {
        do { at = at.getPrevious(); } while (at != null && at.getOpcode() < 0);
        if (at == null) throw new IllegalArgumentException("missing producer");
        return at;
    }

    private static int intLocal(AbstractInsnNode node) {
        if (!(node instanceof VarInsnNode load) || load.getOpcode() != ILOAD)
            throw new IllegalArgumentException("operand did not come from an int local");
        return load.var;
    }

    public static void main(String[] args) throws Exception {
        ClassReader reader = new ClassReader(Files.readAllBytes(Path.of(args[0])));
        ClassNode type = new ClassNode();
        reader.accept(type, 0);
        MethodNode method = type.methods.stream().filter(m -> m.name.equals("history") && m.desc.equals("(I)I"))
                .findFirst().orElseThrow();
        List<MethodInsnNode> frames = new ArrayList<>();
        int seed = -1, mask = -1;
        for (AbstractInsnNode n : method.instructions) {
            if (n instanceof MethodInsnNode call) {
                if (call.owner.equals("streams/Partitions") && call.name.equals("framed") && call.desc.equals("(I)[B"))
                    frames.add(call);
                if (call.owner.equals("net/jpountz/xxhash/XXHashFactory") && call.name.equals("newStreamingHash32")
                        && call.desc.equals("(I)Lnet/jpountz/xxhash/StreamingXXHash32;")) {
                    if (seed != -1) throw new IllegalArgumentException("ambiguous receiver seed");
                    seed = intLocal(prev(call));
                }
            } else if (n.getOpcode() == IAND) {
                AbstractInsnNode shift = prev(n), index = prev(shift), one = prev(index);
                if (shift.getOpcode() != ISHL || index.getOpcode() != ILOAD || one.getOpcode() != ICONST_1 || mask != -1)
                    throw new IllegalArgumentException("cut bit is not mask & (1 << index)");
                mask = intLocal(prev(one));
            }
        }
        if (!type.name.equals("streams/Partitions") || frames.size()!=2 || seed<0 || mask<0 || !method.tryCatchBlocks.isEmpty())
            throw new IllegalArgumentException("unexpected original entry");
        MethodInsnNode prefix = frames.get(0);
        if (!(prev(prefix) instanceof IntInsnNode size) || size.operand != 15)
            throw new IllegalArgumentException("fixed prefix differs");
        int length = intLocal(prev(frames.get(1)));
        for (AbstractInsnNode n=prefix; n!=null; n=n.getNext()) {
            int stored = n instanceof IincInsnNode i ? i.var : n instanceof VarInsnNode v && v.getOpcode()==ISTORE ? v.var : -1;
            if (stored==length || stored==seed || stored==mask) throw new IllegalArgumentException("decoded coordinate overwritten");
        }
        AbstractInsnNode n=prefix;
        while (n!=null) { AbstractInsnNode after=n.getNext(); method.instructions.remove(n); n=after; }
        method.localVariables = null;
        method.instructions.add(new InsnNode(POP)); // the argument to the unchanged first framed() call
        for (int local : new int[]{0,seed,length,mask}) method.instructions.add(new VarInsnNode(ILOAD,local));
        method.instructions.add(new MethodInsnNode(INVOKESTATIC,"streams/PrefixCheck","accept","(IIII)I",false));
        method.instructions.add(new InsnNode(IRETURN));
        ClassWriter writer = new ClassWriter(reader,ClassWriter.COMPUTE_FRAMES | ClassWriter.COMPUTE_MAXS);
        type.accept(writer);
        Files.write(Path.of(args[1]),writer.toByteArray());
        System.out.println("seed local " + seed + " length local " + length + " cut mask local " + mask);
    }
}
