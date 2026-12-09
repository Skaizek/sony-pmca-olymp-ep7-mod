.class public Lcom/sony/imaging/app/pictureeffectplus/shooting/camera/CustomLut;
.super Ljava/lang/Object;
.source "CustomLut.java"

# On-camera custom .cube loader for the Olympus EP7 Standard preset (watercolor slot).
#   <sdcard>/EP7LUT/<name>.CUB      any .CUB/.CUBE file (8.3 names on the camera, e.g. MYLOOK~1.CUB)
#   <sdcard>/EP7LUT/STANDARD.TXT    cache: curve + matrix, reused while the .CUB is unchanged
#   <sdcard>/EP7LUT/ERROR.TXT       written if the LUT cannot be used (Standard then stays neutral)
# Same maths as tools/color_bench/decompose_cube.py. Reference: tools/custom_lut/CustomLut.java
#
# Work array W (double[32]):
#   0-2 sample input r,g,b   3-5 sample output   6-8 curve(r), curve(g), curve(b)
#   9 s00  10 s01  11 s11  12-14 t0[c]  15-17 t1[c]  18-20 dr,dg,db  21 scratch
# Index array I (int[6]): r0*3, r1*3, g0*3n, g1*3n, b0*3n^2, b1*3n^2

.field private static sTried:Z
.field private static sMatrix:[I
.field private static sGamma:[B


.method public constructor <init>()V
    .locals 0
    invoke-direct {p0}, Ljava/lang/Object;-><init>()V
    return-void
.end method


.method public static declared-synchronized getMatrix()[I
    .locals 1
    invoke-static {}, Lcom/sony/imaging/app/pictureeffectplus/shooting/camera/CustomLut;->load()V
    sget-object v0, Lcom/sony/imaging/app/pictureeffectplus/shooting/camera/CustomLut;->sMatrix:[I
    return-object v0
.end method


.method public static declared-synchronized getGamma()[B
    .locals 1
    invoke-static {}, Lcom/sony/imaging/app/pictureeffectplus/shooting/camera/CustomLut;->load()V
    sget-object v0, Lcom/sony/imaging/app/pictureeffectplus/shooting/camera/CustomLut;->sGamma:[B
    return-object v0
.end method


.method private static load()V
    .locals 1

    sget-boolean v0, Lcom/sony/imaging/app/pictureeffectplus/shooting/camera/CustomLut;->sTried:Z
    if-eqz v0, :cond_run
    return-void

    :cond_run
    const/4 v0, 0x1
    sput-boolean v0, Lcom/sony/imaging/app/pictureeffectplus/shooting/camera/CustomLut;->sTried:Z

    :try_start_0
    invoke-static {}, Lcom/sony/imaging/app/pictureeffectplus/shooting/camera/CustomLut;->loadInner()V
    :try_end_0
    .catch Ljava/lang/Throwable; {:try_start_0 .. :try_end_0} :catch_0
    return-void

    :catch_0
    move-exception v0
    invoke-static {v0}, Lcom/sony/imaging/app/pictureeffectplus/shooting/camera/CustomLut;->reportError(Ljava/lang/Throwable;)V
    const/4 v0, 0x0
    sput-object v0, Lcom/sony/imaging/app/pictureeffectplus/shooting/camera/CustomLut;->sMatrix:[I
    sput-object v0, Lcom/sony/imaging/app/pictureeffectplus/shooting/camera/CustomLut;->sGamma:[B
    return-void
.end method


.method private static lutDir()Ljava/io/File;
    .locals 3

    invoke-static {}, Landroid/os/Environment;->getExternalStorageDirectory()Ljava/io/File;
    move-result-object v0
    if-nez v0, :cond_root
    new-instance v0, Ljava/io/File;
    const-string v1, "/sdcard"
    invoke-direct {v0, v1}, Ljava/io/File;-><init>(Ljava/lang/String;)V

    :cond_root
    new-instance v1, Ljava/io/File;
    const-string v2, "EP7LUT"
    invoke-direct {v1, v0, v2}, Ljava/io/File;-><init>(Ljava/io/File;Ljava/lang/String;)V
    return-object v1
.end method


.method private static reportError(Ljava/lang/Throwable;)V
    .locals 4

    :try_start_0
    invoke-static {}, Lcom/sony/imaging/app/pictureeffectplus/shooting/camera/CustomLut;->lutDir()Ljava/io/File;
    move-result-object v0
    new-instance v1, Ljava/io/File;
    const-string v2, "ERROR.TXT"
    invoke-direct {v1, v0, v2}, Ljava/io/File;-><init>(Ljava/io/File;Ljava/lang/String;)V
    new-instance v2, Ljava/io/FileWriter;
    invoke-direct {v2, v1}, Ljava/io/FileWriter;-><init>(Ljava/io/File;)V
    invoke-virtual {p0}, Ljava/lang/Throwable;->toString()Ljava/lang/String;
    move-result-object v3
    invoke-virtual {v2, v3}, Ljava/io/Writer;->write(Ljava/lang/String;)V
    invoke-virtual {v2}, Ljava/io/Writer;->close()V
    :try_end_0
    .catch Ljava/lang/Throwable; {:try_start_0 .. :try_end_0} :catch_0
    return-void

    :catch_0
    move-exception v0
    return-void
.end method


.method private static loadInner()V
    .locals 14

    invoke-static {}, Lcom/sony/imaging/app/pictureeffectplus/shooting/camera/CustomLut;->lutDir()Ljava/io/File;
    move-result-object v1
    invoke-virtual {v1}, Ljava/io/File;->isDirectory()Z
    move-result v2
    if-nez v2, :cond_dir
    return-void

    :cond_dir
    invoke-virtual {v1}, Ljava/io/File;->list()[Ljava/lang/String;
    move-result-object v2
    if-nez v2, :cond_names
    return-void

    :cond_names
    const/4 v3, 0x0
    const/4 v9, 0x0
    const/4 v4, 0x0
    array-length v5, v2

    # first .CUB/.CUBE that can actually be opened (listed name, else its FAT 8.3 short name)
    :loop_names
    if-ge v4, v5, :loop_names_end
    aget-object v6, v2, v4
    invoke-virtual {v6}, Ljava/lang/String;->toUpperCase()Ljava/lang/String;
    move-result-object v7
    const-string v8, ".CUB"
    invoke-virtual {v7, v8}, Ljava/lang/String;->endsWith(Ljava/lang/String;)Z
    move-result v8
    if-nez v8, :match
    const-string v8, ".CUBE"
    invoke-virtual {v7, v8}, Ljava/lang/String;->endsWith(Ljava/lang/String;)Z
    move-result v8
    if-eqz v8, :next_name

    :match
    move-object v9, v6
    invoke-static {v1, v6}, Lcom/sony/imaging/app/pictureeffectplus/shooting/camera/CustomLut;->resolve(Ljava/io/File;Ljava/lang/String;)Ljava/io/File;
    move-result-object v3
    if-nez v3, :loop_names_end

    :next_name
    add-int/lit8 v4, v4, 0x1
    goto :loop_names

    :loop_names_end
    if-nez v3, :cond_cube
    if-nez v9, :cube_unopenable
    return-void

    :cube_unopenable
    new-instance v10, Ljava/lang/StringBuilder;
    invoke-direct {v10}, Ljava/lang/StringBuilder;-><init>()V
    const-string v11, "Cannot open "
    invoke-virtual {v10, v11}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;
    invoke-virtual {v10, v9}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;
    const-string v11, " - rename it to a short name such as CUSTOM.CUB (max 8 letters + .CUB)"
    invoke-virtual {v10, v11}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;
    invoke-virtual {v10}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;
    move-result-object v11
    new-instance v10, Ljava/lang/Exception;
    invoke-direct {v10, v11}, Ljava/lang/Exception;-><init>(Ljava/lang/String;)V
    throw v10

    # key = name|length|lastModified
    :cond_cube
    new-instance v4, Ljava/lang/StringBuilder;
    invoke-direct {v4}, Ljava/lang/StringBuilder;-><init>()V
    invoke-virtual {v3}, Ljava/io/File;->getName()Ljava/lang/String;
    move-result-object v5
    invoke-virtual {v4, v5}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;
    const/16 v5, 0x7c
    invoke-virtual {v4, v5}, Ljava/lang/StringBuilder;->append(C)Ljava/lang/StringBuilder;
    invoke-virtual {v3}, Ljava/io/File;->length()J
    move-result-wide v5
    invoke-virtual {v4, v5, v6}, Ljava/lang/StringBuilder;->append(J)Ljava/lang/StringBuilder;
    const/16 v5, 0x7c
    invoke-virtual {v4, v5}, Ljava/lang/StringBuilder;->append(C)Ljava/lang/StringBuilder;
    invoke-virtual {v3}, Ljava/io/File;->lastModified()J
    move-result-wide v5
    invoke-virtual {v4, v5, v6}, Ljava/lang/StringBuilder;->append(J)Ljava/lang/StringBuilder;
    invoke-virtual {v4}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;
    move-result-object v4

    new-instance v5, Ljava/io/File;
    const-string v6, "STANDARD.TXT"
    invoke-direct {v5, v1, v6}, Ljava/io/File;-><init>(Ljava/io/File;Ljava/lang/String;)V
    const/16 v6, 0x400
    new-array v6, v6, [I
    const/16 v7, 0x9
    new-array v7, v7, [I

    invoke-static {v5, v4, v6, v7}, Lcom/sony/imaging/app/pictureeffectplus/shooting/camera/CustomLut;->readCache(Ljava/io/File;Ljava/lang/String;[I[I)Z
    move-result v8
    if-nez v8, :cond_have
    invoke-static {v3, v6, v7}, Lcom/sony/imaging/app/pictureeffectplus/shooting/camera/CustomLut;->decompose(Ljava/io/File;[I[I)V
    invoke-static {v5, v4, v6, v7}, Lcom/sony/imaging/app/pictureeffectplus/shooting/camera/CustomLut;->writeCache(Ljava/io/File;Ljava/lang/String;[I[I)V

    :cond_have
    invoke-static {v6, v7}, Lcom/sony/imaging/app/pictureeffectplus/shooting/camera/CustomLut;->validate([I[I)V

    # 1024 x 16-bit little-endian, the hook's gamma format
    const/16 v8, 0x800
    new-array v8, v8, [B
    const/4 v9, 0x0
    const/16 v10, 0x400

    :loop_g
    if-ge v9, v10, :loop_g_end
    aget v11, v6, v9
    add-int v12, v9, v9
    int-to-byte v13, v11
    aput-byte v13, v8, v12
    shr-int/lit8 v13, v11, 0x8
    int-to-byte v13, v13
    add-int/lit8 v12, v12, 0x1
    aput-byte v13, v8, v12
    add-int/lit8 v9, v9, 0x1
    goto :loop_g

    :loop_g_end
    sput-object v8, Lcom/sony/imaging/app/pictureeffectplus/shooting/camera/CustomLut;->sGamma:[B
    sput-object v7, Lcom/sony/imaging/app/pictureeffectplus/shooting/camera/CustomLut;->sMatrix:[I

    new-instance v9, Ljava/io/File;
    const-string v10, "ERROR.TXT"
    invoke-direct {v9, v1, v10}, Ljava/io/File;-><init>(Ljava/io/File;Ljava/lang/String;)V
    invoke-virtual {v9}, Ljava/io/File;->delete()Z
    return-void
.end method


.method private static resolve(Ljava/io/File;Ljava/lang/String;)Ljava/io/File;
    .locals 4

    new-instance v0, Ljava/io/File;
    invoke-direct {v0, p0, p1}, Ljava/io/File;-><init>(Ljava/io/File;Ljava/lang/String;)V
    invoke-virtual {v0}, Ljava/io/File;->isFile()Z
    move-result v3
    if-eqz v3, :try_short
    return-object v0

    # some cameras list the long name but only open the 8.3 alias (NAME~1.CUB, ~2, ...)
    :try_short
    const/4 v1, 0x1
    :loop_n
    const/4 v2, 0x5
    if-ge v1, v2, :none
    invoke-static {p1, v1}, Lcom/sony/imaging/app/pictureeffectplus/shooting/camera/CustomLut;->shortName(Ljava/lang/String;I)Ljava/lang/String;
    move-result-object v2
    if-eqz v2, :none
    new-instance v0, Ljava/io/File;
    invoke-direct {v0, p0, v2}, Ljava/io/File;-><init>(Ljava/io/File;Ljava/lang/String;)V
    invoke-virtual {v0}, Ljava/io/File;->isFile()Z
    move-result v3
    if-eqz v3, :next_n
    return-object v0
    :next_n
    add-int/lit8 v1, v1, 0x1
    goto :loop_n

    :none
    const/4 v0, 0x0
    return-object v0
.end method


# FAT long-name -> 8.3 alias: upper case, drop spaces/dots from the base, base[0:6] + "~n", ext[0:3]
.method private static shortName(Ljava/lang/String;I)Ljava/lang/String;
    .locals 7

    invoke-virtual {p0}, Ljava/lang/String;->toUpperCase()Ljava/lang/String;
    move-result-object v0
    const/16 v1, 0x2e
    invoke-virtual {v0, v1}, Ljava/lang/String;->lastIndexOf(I)I
    move-result v1
    if-lez v1, :none
    const/4 v2, 0x0
    invoke-virtual {v0, v2, v1}, Ljava/lang/String;->substring(II)Ljava/lang/String;
    move-result-object v2
    add-int/lit8 v3, v1, 0x1
    invoke-virtual {v0, v3}, Ljava/lang/String;->substring(I)Ljava/lang/String;
    move-result-object v3

    new-instance v4, Ljava/lang/StringBuilder;
    invoke-direct {v4}, Ljava/lang/StringBuilder;-><init>()V
    const/4 v5, 0x0
    :loop_c
    invoke-virtual {v2}, Ljava/lang/String;->length()I
    move-result v6
    if-ge v5, v6, :loop_c_end
    invoke-virtual {v2, v5}, Ljava/lang/String;->charAt(I)C
    move-result v6
    const/16 v1, 0x20
    if-eq v6, v1, :skip_c
    const/16 v1, 0x2e
    if-eq v6, v1, :skip_c
    invoke-virtual {v4, v6}, Ljava/lang/StringBuilder;->append(C)Ljava/lang/StringBuilder;
    :skip_c
    add-int/lit8 v5, v5, 0x1
    goto :loop_c

    :loop_c_end
    invoke-virtual {v4}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;
    move-result-object v2
    invoke-virtual {v2}, Ljava/lang/String;->length()I
    move-result v5
    const/4 v6, 0x6
    if-le v5, v6, :base_ok
    const/4 v5, 0x0
    invoke-virtual {v2, v5, v6}, Ljava/lang/String;->substring(II)Ljava/lang/String;
    move-result-object v2
    :base_ok
    invoke-virtual {v3}, Ljava/lang/String;->length()I
    move-result v5
    const/4 v6, 0x3
    if-le v5, v6, :ext_ok
    const/4 v5, 0x0
    invoke-virtual {v3, v5, v6}, Ljava/lang/String;->substring(II)Ljava/lang/String;
    move-result-object v3
    :ext_ok

    new-instance v4, Ljava/lang/StringBuilder;
    invoke-direct {v4}, Ljava/lang/StringBuilder;-><init>()V
    invoke-virtual {v4, v2}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;
    const/16 v5, 0x7e
    invoke-virtual {v4, v5}, Ljava/lang/StringBuilder;->append(C)Ljava/lang/StringBuilder;
    invoke-virtual {v4, p1}, Ljava/lang/StringBuilder;->append(I)Ljava/lang/StringBuilder;
    const/16 v5, 0x2e
    invoke-virtual {v4, v5}, Ljava/lang/StringBuilder;->append(C)Ljava/lang/StringBuilder;
    invoke-virtual {v4, v3}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;
    invoke-virtual {v4}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;
    move-result-object v0
    return-object v0

    :none
    const/4 v0, 0x0
    return-object v0
.end method


.method private static validate([I[I)V
    .locals 3

    const/4 v0, 0x0
    :loop_g
    const/16 v1, 0x400
    if-ge v0, v1, :loop_g_end
    aget v1, p0, v0
    if-ltz v1, :bad
    const/16 v2, 0x3ff
    if-gt v1, v2, :bad
    add-int/lit8 v0, v0, 0x1
    goto :loop_g

    :loop_g_end
    const/4 v0, 0x0
    :loop_m
    const/16 v1, 0x9
    if-ge v0, v1, :loop_m_end
    aget v1, p1, v0
    const/16 v2, -0x800
    if-lt v1, v2, :bad
    const/16 v2, 0x800
    if-gt v1, v2, :bad
    add-int/lit8 v0, v0, 0x1
    goto :loop_m

    :loop_m_end
    return-void

    :bad
    new-instance v0, Ljava/lang/Exception;
    const-string v1, "LUT curve/matrix out of the camera\'s range"
    invoke-direct {v0, v1}, Ljava/lang/Exception;-><init>(Ljava/lang/String;)V
    throw v0
.end method


.method private static readCache(Ljava/io/File;Ljava/lang/String;[I[I)Z
    .locals 6

    invoke-virtual {p0}, Ljava/io/File;->isFile()Z
    move-result v0
    if-nez v0, :cond_exists
    const/4 v0, 0x0
    return v0

    :cond_exists
    const/4 v1, 0x0

    :try_start_0
    new-instance v2, Ljava/io/FileReader;
    invoke-direct {v2, p0}, Ljava/io/FileReader;-><init>(Ljava/io/File;)V
    new-instance v3, Ljava/io/BufferedReader;
    invoke-direct {v3, v2}, Ljava/io/BufferedReader;-><init>(Ljava/io/Reader;)V
    move-object v1, v3

    invoke-virtual {v1}, Ljava/io/BufferedReader;->readLine()Ljava/lang/String;
    move-result-object v3
    const-string v2, "EP7LUT1"
    invoke-virtual {v2, v3}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v2
    if-eqz v2, :fail

    invoke-virtual {v1}, Ljava/io/BufferedReader;->readLine()Ljava/lang/String;
    move-result-object v3
    invoke-virtual {p1, v3}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v2
    if-eqz v2, :fail

    invoke-virtual {v1}, Ljava/io/BufferedReader;->readLine()Ljava/lang/String;
    move-result-object v3
    new-instance v2, Ljava/util/StringTokenizer;
    invoke-direct {v2, v3}, Ljava/util/StringTokenizer;-><init>(Ljava/lang/String;)V
    const/4 v4, 0x0
    :loop_m
    const/16 v5, 0x9
    if-ge v4, v5, :loop_m_end
    invoke-virtual {v2}, Ljava/util/StringTokenizer;->nextToken()Ljava/lang/String;
    move-result-object v5
    invoke-static {v5}, Ljava/lang/Integer;->parseInt(Ljava/lang/String;)I
    move-result v5
    aput v5, p3, v4
    add-int/lit8 v4, v4, 0x1
    goto :loop_m

    :loop_m_end
    invoke-virtual {v1}, Ljava/io/BufferedReader;->readLine()Ljava/lang/String;
    move-result-object v3
    new-instance v2, Ljava/util/StringTokenizer;
    invoke-direct {v2, v3}, Ljava/util/StringTokenizer;-><init>(Ljava/lang/String;)V
    const/4 v4, 0x0
    :loop_g
    const/16 v5, 0x400
    if-ge v4, v5, :loop_g_end
    invoke-virtual {v2}, Ljava/util/StringTokenizer;->nextToken()Ljava/lang/String;
    move-result-object v5
    invoke-static {v5}, Ljava/lang/Integer;->parseInt(Ljava/lang/String;)I
    move-result v5
    aput v5, p2, v4
    add-int/lit8 v4, v4, 0x1
    goto :loop_g

    :loop_g_end
    invoke-virtual {v1}, Ljava/io/BufferedReader;->close()V
    const/4 v0, 0x1
    return v0

    :fail
    invoke-virtual {v1}, Ljava/io/BufferedReader;->close()V
    const/4 v0, 0x0
    return v0
    :try_end_0
    .catch Ljava/lang/Throwable; {:try_start_0 .. :try_end_0} :catch_0

    :catch_0
    move-exception v0
    if-eqz v1, :ret_false
    :try_start_1
    invoke-virtual {v1}, Ljava/io/BufferedReader;->close()V
    :try_end_1
    .catch Ljava/lang/Throwable; {:try_start_1 .. :try_end_1} :catch_1
    goto :ret_false

    :catch_1
    move-exception v0

    :ret_false
    const/4 v0, 0x0
    return v0
.end method


.method private static writeCache(Ljava/io/File;Ljava/lang/String;[I[I)V
    .locals 6

    const/4 v3, 0x0

    :try_start_0
    new-instance v0, Ljava/lang/StringBuilder;
    const/16 v1, 0x2000
    invoke-direct {v0, v1}, Ljava/lang/StringBuilder;-><init>(I)V
    const-string v1, "EP7LUT1\n"
    invoke-virtual {v0, v1}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;
    invoke-virtual {v0, p1}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;
    const/16 v1, 0xa
    invoke-virtual {v0, v1}, Ljava/lang/StringBuilder;->append(C)Ljava/lang/StringBuilder;

    const/4 v2, 0x0
    :loop_m
    const/16 v1, 0x9
    if-ge v2, v1, :loop_m_end
    if-eqz v2, :m_nosp
    const/16 v1, 0x20
    invoke-virtual {v0, v1}, Ljava/lang/StringBuilder;->append(C)Ljava/lang/StringBuilder;
    :m_nosp
    aget v1, p3, v2
    invoke-virtual {v0, v1}, Ljava/lang/StringBuilder;->append(I)Ljava/lang/StringBuilder;
    add-int/lit8 v2, v2, 0x1
    goto :loop_m

    :loop_m_end
    const/16 v1, 0xa
    invoke-virtual {v0, v1}, Ljava/lang/StringBuilder;->append(C)Ljava/lang/StringBuilder;

    const/4 v2, 0x0
    :loop_g
    const/16 v1, 0x400
    if-ge v2, v1, :loop_g_end
    if-eqz v2, :g_nosp
    const/16 v1, 0x20
    invoke-virtual {v0, v1}, Ljava/lang/StringBuilder;->append(C)Ljava/lang/StringBuilder;
    :g_nosp
    aget v1, p2, v2
    invoke-virtual {v0, v1}, Ljava/lang/StringBuilder;->append(I)Ljava/lang/StringBuilder;
    add-int/lit8 v2, v2, 0x1
    goto :loop_g

    :loop_g_end
    const/16 v1, 0xa
    invoke-virtual {v0, v1}, Ljava/lang/StringBuilder;->append(C)Ljava/lang/StringBuilder;
    invoke-virtual {v0}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;
    move-result-object v1

    new-instance v4, Ljava/io/FileWriter;
    invoke-direct {v4, p0}, Ljava/io/FileWriter;-><init>(Ljava/io/File;)V
    move-object v3, v4
    invoke-virtual {v3, v1}, Ljava/io/Writer;->write(Ljava/lang/String;)V
    invoke-virtual {v3}, Ljava/io/Writer;->close()V
    const/4 v3, 0x0
    :try_end_0
    .catch Ljava/lang/Throwable; {:try_start_0 .. :try_end_0} :catch_0

    :ret
    return-void

    :catch_0
    move-exception v0
    if-eqz v3, :ret
    :try_start_1
    invoke-virtual {v3}, Ljava/io/Writer;->close()V
    :try_end_1
    .catch Ljava/lang/Throwable; {:try_start_1 .. :try_end_1} :catch_1
    goto :ret

    :catch_1
    move-exception v0
    goto :ret
.end method


.method private static parseCube(Ljava/io/File;)[F
    .locals 11

    new-instance v1, Ljava/io/FileReader;
    invoke-direct {v1, p0}, Ljava/io/FileReader;-><init>(Ljava/io/File;)V
    new-instance v0, Ljava/io/BufferedReader;
    const/high16 v2, 0x10000
    invoke-direct {v0, v1, v2}, Ljava/io/BufferedReader;-><init>(Ljava/io/Reader;I)V

    const/4 v1, 0x0
    const/4 v2, 0x0
    const/4 v3, 0x0
    const/4 v4, 0x0

    :try_start_0
    :loop
    invoke-virtual {v0}, Ljava/io/BufferedReader;->readLine()Ljava/lang/String;
    move-result-object v5
    if-eqz v5, :eof
    invoke-virtual {v5}, Ljava/lang/String;->trim()Ljava/lang/String;
    move-result-object v5
    invoke-virtual {v5}, Ljava/lang/String;->length()I
    move-result v6
    if-eqz v6, :loop
    const/4 v6, 0x0
    invoke-virtual {v5, v6}, Ljava/lang/String;->charAt(I)C
    move-result v6
    const/16 v7, 0x23
    if-eq v6, v7, :loop

    const-string v7, "LUT_3D_SIZE"
    invoke-virtual {v5, v7}, Ljava/lang/String;->startsWith(Ljava/lang/String;)Z
    move-result v7
    if-eqz v7, :not_size
    const/16 v7, 0xb
    invoke-virtual {v5, v7}, Ljava/lang/String;->substring(I)Ljava/lang/String;
    move-result-object v7
    invoke-virtual {v7}, Ljava/lang/String;->trim()Ljava/lang/String;
    move-result-object v7
    invoke-static {v7}, Ljava/lang/Integer;->parseInt(Ljava/lang/String;)I
    move-result v1
    mul-int v2, v1, v1
    mul-int/2addr v2, v1
    mul-int/lit8 v7, v2, 0x3
    new-array v4, v7, [F
    goto :loop

    :not_size
    if-eqz v4, :loop
    if-ge v3, v2, :loop
    const/16 v7, 0x30
    if-lt v6, v7, :chk_sign
    const/16 v7, 0x39
    if-le v6, v7, :is_num
    :chk_sign
    const/16 v7, 0x2d
    if-eq v6, v7, :is_num
    const/16 v7, 0x2e
    if-eq v6, v7, :is_num
    const/16 v7, 0x2b
    if-eq v6, v7, :is_num
    goto :loop

    :is_num
    new-instance v7, Ljava/util/StringTokenizer;
    invoke-direct {v7, v5}, Ljava/util/StringTokenizer;-><init>(Ljava/lang/String;)V
    invoke-virtual {v7}, Ljava/util/StringTokenizer;->countTokens()I
    move-result v8
    const/4 v9, 0x3
    if-ne v8, v9, :loop
    mul-int/lit8 v8, v3, 0x3
    invoke-virtual {v7}, Ljava/util/StringTokenizer;->nextToken()Ljava/lang/String;
    move-result-object v9
    invoke-static {v9}, Ljava/lang/Float;->parseFloat(Ljava/lang/String;)F
    move-result v9
    aput v9, v4, v8
    add-int/lit8 v8, v8, 0x1
    invoke-virtual {v7}, Ljava/util/StringTokenizer;->nextToken()Ljava/lang/String;
    move-result-object v9
    invoke-static {v9}, Ljava/lang/Float;->parseFloat(Ljava/lang/String;)F
    move-result v9
    aput v9, v4, v8
    add-int/lit8 v8, v8, 0x1
    invoke-virtual {v7}, Ljava/util/StringTokenizer;->nextToken()Ljava/lang/String;
    move-result-object v9
    invoke-static {v9}, Ljava/lang/Float;->parseFloat(Ljava/lang/String;)F
    move-result v9
    aput v9, v4, v8
    add-int/lit8 v3, v3, 0x1
    goto :loop

    :eof
    :try_end_0
    .catchall {:try_start_0 .. :try_end_0} :catchall_0

    invoke-virtual {v0}, Ljava/io/BufferedReader;->close()V
    if-eqz v4, :bad
    const/4 v5, 0x2
    if-lt v1, v5, :bad
    if-ne v3, v2, :bad
    return-object v4

    :bad
    new-instance v5, Ljava/lang/Exception;
    const-string v6, "Not a valid 3D .cube file (LUT_3D_SIZE / point count)"
    invoke-direct {v5, v6}, Ljava/lang/Exception;-><init>(Ljava/lang/String;)V
    throw v5

    :catchall_0
    move-exception v5
    invoke-virtual {v0}, Ljava/io/BufferedReader;->close()V
    throw v5
.end method


.method private static decompose(Ljava/io/File;[I[I)V
    .locals 5

    invoke-static {p0}, Lcom/sony/imaging/app/pictureeffectplus/shooting/camera/CustomLut;->parseCube(Ljava/io/File;)[F
    move-result-object v0

    # n from lut.length = 3 n^3
    array-length v2, v0
    const/4 v1, 0x2
    :loop_n
    mul-int v3, v1, v1
    mul-int/2addr v3, v1
    mul-int/lit8 v3, v3, 0x3
    if-ge v3, v2, :loop_n_end
    add-int/lit8 v1, v1, 0x1
    goto :loop_n
    :loop_n_end

    const/16 v3, 0x20
    new-array v3, v3, [D
    invoke-static {v0, v1, p1, v3}, Lcom/sony/imaging/app/pictureeffectplus/shooting/camera/CustomLut;->gammaFromLut([FI[I[D)V
    invoke-static {v0, v1, p1, p2, v3}, Lcom/sony/imaging/app/pictureeffectplus/shooting/camera/CustomLut;->fitMatrix([FI[I[I[D)V
    return-void
.end method


# W[0..2] = (r, g, b) -> W[3..5] trilinear sample, clipped 0..1
.method private static sample([FI[D[I)V
    .locals 12

    # ---- per axis: index offsets into I, fractions into W[18+a] ----
    add-int/lit8 v1, p1, -0x1
    int-to-double v2, v1
    const/4 v0, 0x0
    const/4 v4, 0x3

    :loop_axis
    const/4 v5, 0x3
    if-ge v0, v5, :loop_axis_end
    aget-wide v6, p2, v0
    mul-double/2addr v6, v2
    const-wide/16 v8, 0x0
    cmpg-double v10, v6, v8
    if-gez v10, :ax_not_neg
    move-wide v6, v8
    :ax_not_neg
    cmpl-double v10, v6, v2
    if-lez v10, :ax_not_big
    move-wide v6, v2
    :ax_not_big
    double-to-int v8, v6
    add-int/lit8 v9, v8, 0x1
    if-le v9, v1, :ax_i1_ok
    move v9, v1
    :ax_i1_ok
    mul-int v10, v8, v4
    add-int v5, v0, v0
    aput v10, p3, v5
    mul-int v10, v9, v4
    add-int/lit8 v5, v5, 0x1
    aput v10, p3, v5
    int-to-double v9, v8
    sub-double/2addr v6, v9
    add-int/lit8 v5, v0, 0x12
    aput-wide v6, p2, v5
    mul-int/2addr v4, p1
    add-int/lit8 v0, v0, 0x1
    goto :loop_axis

    :loop_axis_end
    # ---- per channel trilinear ----
    const/4 v0, 0x0

    :loop_c
    const/4 v1, 0x3
    if-ge v0, v1, :loop_c_end

    # c00 (b0,g0) -> v2 ; c10 (b0,g1) -> v4
    const/4 v1, 0x4
    aget v1, p3, v1
    const/4 v6, 0x2
    aget v6, p3, v6
    add-int/2addr v1, v6
    add-int/2addr v1, v0
    invoke-static {p0, p3, p2, v1}, Lcom/sony/imaging/app/pictureeffectplus/shooting/camera/CustomLut;->edge([F[I[DI)D
    move-result-wide v2
    const/4 v1, 0x4
    aget v1, p3, v1
    const/4 v6, 0x3
    aget v6, p3, v6
    add-int/2addr v1, v6
    add-int/2addr v1, v0
    invoke-static {p0, p3, p2, v1}, Lcom/sony/imaging/app/pictureeffectplus/shooting/camera/CustomLut;->edge([F[I[DI)D
    move-result-wide v4
    # c0 = c00*(1-dg) + c10*dg  -> W[21]
    const/16 v1, 0x13
    aget-wide v6, p2, v1
    const-wide/high16 v8, 0x3ff0000000000000L
    sub-double/2addr v8, v6
    mul-double/2addr v2, v8
    mul-double/2addr v4, v6
    add-double/2addr v2, v4
    const/16 v1, 0x15
    aput-wide v2, p2, v1

    # c01 (b1,g0) -> v2 ; c11 (b1,g1) -> v4
    const/4 v1, 0x5
    aget v1, p3, v1
    const/4 v6, 0x2
    aget v6, p3, v6
    add-int/2addr v1, v6
    add-int/2addr v1, v0
    invoke-static {p0, p3, p2, v1}, Lcom/sony/imaging/app/pictureeffectplus/shooting/camera/CustomLut;->edge([F[I[DI)D
    move-result-wide v2
    const/4 v1, 0x5
    aget v1, p3, v1
    const/4 v6, 0x3
    aget v6, p3, v6
    add-int/2addr v1, v6
    add-int/2addr v1, v0
    invoke-static {p0, p3, p2, v1}, Lcom/sony/imaging/app/pictureeffectplus/shooting/camera/CustomLut;->edge([F[I[DI)D
    move-result-wide v4
    # c1 = c01*(1-dg) + c11*dg -> v2
    const/16 v1, 0x13
    aget-wide v6, p2, v1
    const-wide/high16 v8, 0x3ff0000000000000L
    sub-double/2addr v8, v6
    mul-double/2addr v2, v8
    mul-double/2addr v4, v6
    add-double/2addr v2, v4

    # v = c0*(1-db) + c1*db -> v4
    const/16 v1, 0x15
    aget-wide v4, p2, v1
    const/16 v1, 0x14
    aget-wide v6, p2, v1
    const-wide/high16 v8, 0x3ff0000000000000L
    sub-double/2addr v8, v6
    mul-double/2addr v4, v8
    mul-double/2addr v2, v6
    add-double/2addr v4, v2

    # clip 0..1
    const-wide/16 v6, 0x0
    cmpg-double v1, v4, v6
    if-gez v1, :c_not_neg
    move-wide v4, v6
    :c_not_neg
    const-wide/high16 v6, 0x3ff0000000000000L
    cmpl-double v1, v4, v6
    if-lez v1, :c_not_big
    move-wide v4, v6
    :c_not_big
    add-int/lit8 v1, v0, 0x3
    aput-wide v4, p2, v1

    add-int/lit8 v0, v0, 0x1
    goto :loop_c

    :loop_c_end
    return-void
.end method


# lut[base+r0off]*(1-dr) + lut[base+r1off]*dr
.method private static edge([F[I[DI)D
    .locals 10

    const/4 v0, 0x0
    aget v0, p1, v0
    add-int/2addr v0, p3
    aget v0, p0, v0
    float-to-double v2, v0
    const/4 v0, 0x1
    aget v0, p1, v0
    add-int/2addr v0, p3
    aget v0, p0, v0
    float-to-double v4, v0
    const/16 v0, 0x12
    aget-wide v6, p2, v0
    const-wide/high16 v8, 0x3ff0000000000000L
    sub-double/2addr v8, v6
    mul-double/2addr v2, v8
    mul-double/2addr v4, v6
    add-double/2addr v2, v4
    return-wide v2
.end method


# gamma table value at x (0..1), linearly interpolated, as 0..1
.method private static curve([ID)D
    .locals 8

    const-wide v0, 0x408ff80000000000L
    mul-double/2addr v0, p1
    const-wide/16 v2, 0x0
    cmpg-double v4, v0, v2
    if-gez v4, :not_neg
    move-wide v0, v2
    :not_neg
    const-wide v2, 0x408ff80000000000L
    cmpl-double v4, v0, v2
    if-lez v4, :not_big
    move-wide v0, v2
    :not_big
    double-to-int v4, v0
    add-int/lit8 v5, v4, 0x1
    const/16 v6, 0x3ff
    if-le v5, v6, :c_ok
    move v5, v6
    :c_ok
    int-to-double v2, v4
    sub-double/2addr v0, v2
    aget v5, p0, v5
    aget v4, p0, v4
    sub-int v6, v5, v4
    int-to-double v2, v6
    mul-double/2addr v0, v2
    int-to-double v2, v4
    add-double/2addr v2, v0
    const-wide v0, 0x408ff80000000000L
    div-double/2addr v2, v0
    return-wide v2
.end method


# neutral axis at 1024 knots -> Rec.709 luminance -> g[k] (0..1023)
.method private static gammaFromLut([FI[I[D)V
    .locals 10

    const/4 v0, 0x6
    new-array v0, v0, [I
    const/4 v1, 0x0

    :loop_k
    const/16 v2, 0x400
    if-ge v1, v2, :loop_k_end

    int-to-double v2, v1
    const-wide v4, 0x408ff80000000000L
    div-double/2addr v2, v4
    const/4 v4, 0x0
    aput-wide v2, p3, v4
    const/4 v4, 0x1
    aput-wide v2, p3, v4
    const/4 v4, 0x2
    aput-wide v2, p3, v4
    invoke-static {p0, p1, p3, v0}, Lcom/sony/imaging/app/pictureeffectplus/shooting/camera/CustomLut;->sample([FI[D[I)V

    const/4 v4, 0x3
    aget-wide v2, p3, v4
    const-wide v4, 0x3fcb367a0f9096bcL
    mul-double/2addr v2, v4
    const/4 v6, 0x4
    aget-wide v4, p3, v6
    const-wide v6, 0x3fe6e2eb1c432ca5L
    mul-double/2addr v4, v6
    add-double/2addr v2, v4
    const/4 v6, 0x5
    aget-wide v4, p3, v6
    const-wide v6, 0x3fb27bb2fec56d5dL
    mul-double/2addr v4, v6
    add-double/2addr v2, v4
    const-wide v4, 0x408ff80000000000L
    mul-double/2addr v2, v4

    const-wide/16 v6, 0x0
    cmpg-double v8, v2, v6
    if-gez v8, :g_not_neg
    move-wide v2, v6
    :g_not_neg
    cmpl-double v8, v2, v4
    if-lez v8, :g_not_big
    move-wide v2, v4
    :g_not_big
    invoke-static {v2, v3}, Ljava/lang/Math;->rint(D)D
    move-result-wide v2
    double-to-int v8, v2
    aput v8, p2, v1

    add-int/lit8 v1, v1, 0x1
    goto :loop_k

    :loop_k_end
    return-void
.end method


# 17^3 grid -> normal-equation sums in W[9..17] -> solve into m
.method private static fitMatrix([FI[I[I[D)V
    .locals 9

    const/4 v0, 0x6
    new-array v0, v0, [I
    const/4 v1, 0x0

    :loop_b
    const/16 v4, 0x11
    if-ge v1, v4, :loop_b_end
    int-to-double v5, v1
    const-wide/high16 v7, 0x4030000000000000L
    div-double/2addr v5, v7
    const/4 v4, 0x2
    aput-wide v5, p4, v4
    invoke-static {p2, v5, v6}, Lcom/sony/imaging/app/pictureeffectplus/shooting/camera/CustomLut;->curve([ID)D
    move-result-wide v5
    const/16 v4, 0x8
    aput-wide v5, p4, v4
    const/4 v2, 0x0

    :loop_g
    const/16 v4, 0x11
    if-ge v2, v4, :loop_g_end
    int-to-double v5, v2
    const-wide/high16 v7, 0x4030000000000000L
    div-double/2addr v5, v7
    const/4 v4, 0x1
    aput-wide v5, p4, v4
    invoke-static {p2, v5, v6}, Lcom/sony/imaging/app/pictureeffectplus/shooting/camera/CustomLut;->curve([ID)D
    move-result-wide v5
    const/4 v4, 0x7
    aput-wide v5, p4, v4
    const/4 v3, 0x0

    :loop_r
    const/16 v4, 0x11
    if-ge v3, v4, :loop_r_end
    int-to-double v5, v3
    const-wide/high16 v7, 0x4030000000000000L
    div-double/2addr v5, v7
    const/4 v4, 0x0
    aput-wide v5, p4, v4
    invoke-static {p2, v5, v6}, Lcom/sony/imaging/app/pictureeffectplus/shooting/camera/CustomLut;->curve([ID)D
    move-result-wide v5
    const/4 v4, 0x6
    aput-wide v5, p4, v4
    invoke-static {p0, p1, p4, v0}, Lcom/sony/imaging/app/pictureeffectplus/shooting/camera/CustomLut;->accumulate([FI[D[I)V
    add-int/lit8 v3, v3, 0x1
    goto :loop_r

    :loop_r_end
    add-int/lit8 v2, v2, 0x1
    goto :loop_g

    :loop_g_end
    add-int/lit8 v1, v1, 0x1
    goto :loop_b

    :loop_b_end
    invoke-static {p4, p3}, Lcom/sony/imaging/app/pictureeffectplus/shooting/camera/CustomLut;->solve([D[I)V
    return-void
.end method


# sample at W[0..2]; a0 = cr-cb, a1 = cg-cb; accumulate normal-equation sums
.method private static accumulate([FI[D[I)V
    .locals 12

    invoke-static {p0, p1, p2, p3}, Lcom/sony/imaging/app/pictureeffectplus/shooting/camera/CustomLut;->sample([FI[D[I)V

    # v6 = cb ; a0 -> v2 ; a1 -> v4
    const/16 v0, 0x8
    aget-wide v6, p2, v0
    const/4 v0, 0x6
    aget-wide v2, p2, v0
    sub-double/2addr v2, v6
    const/4 v0, 0x7
    aget-wide v4, p2, v0
    sub-double/2addr v4, v6

    # s00 += a0*a0
    const/16 v0, 0x9
    aget-wide v10, p2, v0
    mul-double v8, v2, v2
    add-double/2addr v10, v8
    aput-wide v10, p2, v0
    # s01 += a0*a1
    const/16 v0, 0xa
    aget-wide v10, p2, v0
    mul-double v8, v2, v4
    add-double/2addr v10, v8
    aput-wide v10, p2, v0
    # s11 += a1*a1
    const/16 v0, 0xb
    aget-wide v10, p2, v0
    mul-double v8, v4, v4
    add-double/2addr v10, v8
    aput-wide v10, p2, v0

    const/4 v1, 0x0
    :loop_c
    const/4 v0, 0x3
    if-ge v1, v0, :loop_c_end
    # y = out[c] - cb -> v6
    add-int/lit8 v0, v1, 0x3
    aget-wide v6, p2, v0
    const/16 v0, 0x8
    aget-wide v8, p2, v0
    sub-double/2addr v6, v8
    # t0[c] += a0*y
    add-int/lit8 v0, v1, 0xc
    aget-wide v10, p2, v0
    mul-double v8, v2, v6
    add-double/2addr v10, v8
    aput-wide v10, p2, v0
    # t1[c] += a1*y
    add-int/lit8 v0, v1, 0xf
    aget-wide v10, p2, v0
    mul-double v8, v4, v6
    add-double/2addr v10, v8
    aput-wide v10, p2, v0
    add-int/lit8 v1, v1, 0x1
    goto :loop_c

    :loop_c_end
    return-void
.end method


# solve the 2x2 normal equations per output row; rows sum to 1024 (Q10)
.method private static solve([D[I)V
    .locals 14

    # det = s00*s11 - s01*s01 -> v2
    const/16 v0, 0x9
    aget-wide v2, p0, v0
    const/16 v0, 0xb
    aget-wide v4, p0, v0
    mul-double/2addr v2, v4
    const/16 v0, 0xa
    aget-wide v4, p0, v0
    aget-wide v6, p0, v0
    mul-double/2addr v4, v6
    sub-double/2addr v2, v4

    const-wide v4, 0x3d719799812dea11L
    cmpg-double v0, v2, v4
    if-gez v0, :det_ok
    neg-double v4, v4
    cmpl-double v0, v2, v4
    if-lez v0, :det_ok
    new-instance v0, Ljava/lang/Exception;
    const-string v1, "LUT matrix fit is singular"
    invoke-direct {v0, v1}, Ljava/lang/Exception;-><init>(Ljava/lang/String;)V
    throw v0

    :det_ok
    const/4 v1, 0x0
    :loop_r
    const/4 v0, 0x3
    if-ge v1, v0, :loop_r_end

    # m0 = (t0*s11 - t1*s01)/det -> v4
    add-int/lit8 v0, v1, 0xc
    aget-wide v4, p0, v0
    const/16 v0, 0xb
    aget-wide v6, p0, v0
    mul-double/2addr v4, v6
    add-int/lit8 v0, v1, 0xf
    aget-wide v8, p0, v0
    const/16 v0, 0xa
    aget-wide v6, p0, v0
    mul-double/2addr v8, v6
    sub-double/2addr v4, v8
    div-double/2addr v4, v2

    # m1 = (s00*t1 - s01*t0)/det -> v8
    const/16 v0, 0x9
    aget-wide v8, p0, v0
    add-int/lit8 v0, v1, 0xf
    aget-wide v6, p0, v0
    mul-double/2addr v8, v6
    const/16 v0, 0xa
    aget-wide v6, p0, v0
    add-int/lit8 v0, v1, 0xc
    aget-wide v10, p0, v0
    mul-double/2addr v6, v10
    sub-double/2addr v8, v6
    div-double/2addr v8, v2

    # m2 = 1 - m0 - m1 -> v6
    const-wide/high16 v6, 0x3ff0000000000000L
    sub-double/2addr v6, v4
    sub-double/2addr v6, v8

    const-wide/high16 v10, 0x4090000000000000L
    mul-int/lit8 v13, v1, 0x3

    mul-double/2addr v4, v10
    invoke-static {v4, v5}, Ljava/lang/Math;->rint(D)D
    move-result-wide v4
    double-to-int v0, v4
    aput v0, p1, v13
    move v12, v0

    mul-double/2addr v8, v10
    invoke-static {v8, v9}, Ljava/lang/Math;->rint(D)D
    move-result-wide v8
    double-to-int v0, v8
    add-int/lit8 v13, v13, 0x1
    aput v0, p1, v13
    add-int/2addr v12, v0

    mul-double/2addr v6, v10
    invoke-static {v6, v7}, Ljava/lang/Math;->rint(D)D
    move-result-wide v6
    double-to-int v0, v6
    add-int/lit8 v13, v13, 0x1
    aput v0, p1, v13
    add-int/2addr v12, v0

    # diagonal fix: m[4r] += 1024 - (q0+q1+q2)
    mul-int/lit8 v13, v1, 0x4
    aget v0, p1, v13
    rsub-int v12, v12, 0x400
    add-int/2addr v0, v12
    aput v0, p1, v13

    add-int/lit8 v1, v1, 0x1
    goto :loop_r

    :loop_r_end
    return-void
.end method
